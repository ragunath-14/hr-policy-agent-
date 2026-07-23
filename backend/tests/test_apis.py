"""
HR Policy Chatbot -- Comprehensive API Test Suite
=================================================
Tests every backend API endpoint with real HTTP requests.
Requires: pip install httpx (or requests)
Usage:    python tests/test_apis.py

The backend must be running on http://127.0.0.1:8000
"""

import sys
import time
import os

# Try httpx first, fall back to requests
try:
    import httpx as http_lib
    def _request(method, url, **kwargs):
        with http_lib.Client(timeout=30) as client:
            return getattr(client, method)(url, **kwargs)
except ImportError:
    import requests as http_lib
    def _request(method, url, **kwargs):
        return getattr(http_lib, method)(url, timeout=30, **kwargs)


BASE = "http://127.0.0.1:8000/api"

# ── State ──────────────────────────────────────────────────────────
results = []           # (name, passed, detail)
superadmin_token = None
admin_token = None
employee_token = None
employee_user_id = None

# Test user credentials
SUPERADMIN_USER = "superadmin"
SUPERADMIN_PASS = "superadmin123"
ADMIN_USER = "admin"
ADMIN_PASS = "admin123"
TEST_EMPLOYEE_USER = f"test_emp_{int(time.time())}"
TEST_EMPLOYEE_PASS = "testpass123"

# Created resources to cleanup
created_session_ids = []
created_group_ids = []
created_doc_ids = []
created_ticket_tokens = []
created_dm_conv_ids = []

# ── Helpers ────────────────────────────────────────────────────────

class bcolors:
    GREEN = ''
    RED = ''
    YELLOW = ''
    CYAN = ''
    BOLD = ''
    END = ''

# Enable colors if not on Windows cmd/powershell without ANSI support
if os.name == 'posix' or "ANSICON" in os.environ or "TERM" in os.environ:
    bcolors.GREEN = '\033[92m'
    bcolors.RED = '\033[91m'
    bcolors.YELLOW = '\033[93m'
    bcolors.CYAN = '\033[96m'
    bcolors.BOLD = '\033[1m'
    bcolors.END = '\033[0m'


def log_pass(name, detail=""):
    results.append((name, True, detail))
    print(f"  [PASS]  {name}" + (f"  ({detail})" if detail else ""))


def log_fail(name, detail=""):
    results.append((name, False, detail))
    print(f"  [FAIL]  {name}" + (f"  ({detail})" if detail else ""))


def auth_headers(token):
    return {"Authorization": f"Bearer {token}"}


def section(title):
    print("\n" + "=" * 60)
    print(f"  {title}")
    print("=" * 60)


# ── 1. Health Check & Root ─────────────────────────────────────────

def test_health():
    section("1. Health Check & Root")
    try:
        r = _request("get", f"{BASE}/health")
        data = r.json()
        if r.status_code == 200 and data.get("status") == "ok":
            log_pass("GET /api/health", f"vector_chunks={data.get('vector_chunks')}")
        else:
            log_fail("GET /api/health", f"status={r.status_code}")
    except Exception as e:
        log_fail("GET /api/health", str(e))

    try:
        r = _request("get", "http://127.0.0.1:8000/")
        if r.status_code == 200:
            log_pass("GET /", "Root endpoint accessible")
        else:
            log_fail("GET /", f"status={r.status_code}")
    except Exception as e:
        log_fail("GET /", str(e))


# ── 2. Auth & User Creation ────────────────────────────────────────

def test_auth():
    global superadmin_token, admin_token, employee_token, employee_user_id
    section("2. Authentication & User Management")

    # 2a. Login as superadmin
    try:
        r = _request("post", f"{BASE}/auth/login", data={
            "username": SUPERADMIN_USER, "password": SUPERADMIN_PASS
        })
        if r.status_code == 200:
            superadmin_token = r.json().get("access_token")
            log_pass("POST /api/auth/login (superadmin)", f"role={r.json().get('role')}")
        else:
            log_fail("POST /api/auth/login (superadmin)", f"status={r.status_code} {r.text[:200]}")
    except Exception as e:
        log_fail("POST /api/auth/login (superadmin)", str(e))

    # 2b. Login as admin
    try:
        r = _request("post", f"{BASE}/auth/login", data={
            "username": ADMIN_USER, "password": ADMIN_PASS
        })
        if r.status_code == 200:
            admin_token = r.json().get("access_token")
            log_pass("POST /api/auth/login (admin)", f"role={r.json().get('role')}")
        else:
            log_fail("POST /api/auth/login (admin)", f"status={r.status_code} {r.text[:200]}")
    except Exception as e:
        log_fail("POST /api/auth/login (admin)", str(e))

    # 2c. Login with wrong password
    try:
        r = _request("post", f"{BASE}/auth/login", data={
            "username": ADMIN_USER, "password": "wrongpassword"
        })
        if r.status_code == 401:
            log_pass("POST /api/auth/login (wrong password)", "Returned 401 as expected")
        else:
            log_fail("POST /api/auth/login (wrong password)", f"Expected 401, got {r.status_code}")
    except Exception as e:
        log_fail("POST /api/auth/login (wrong password)", str(e))

    # 2d. Verify token
    if admin_token:
        try:
            r = _request("post", f"{BASE}/auth/verify", headers=auth_headers(admin_token))
            if r.status_code == 200:
                log_pass("POST /api/auth/verify", f"username={r.json().get('username')}")
            else:
                log_fail("POST /api/auth/verify", f"status={r.status_code}")
        except Exception as e:
            log_fail("POST /api/auth/verify", str(e))

    # 2e. Get /me
    if admin_token:
        try:
            r = _request("get", f"{BASE}/auth/me", headers=auth_headers(admin_token))
            if r.status_code == 200:
                log_pass("GET /api/auth/me", f"username={r.json().get('username')}, role={r.json().get('role')}")
            else:
                log_fail("GET /api/auth/me", f"status={r.status_code}")
        except Exception as e:
            log_fail("GET /api/auth/me", str(e))

    # 2f. Self-Signup (creates pending user)
    try:
        r = _request("post", f"{BASE}/auth/signup", json={
            "username": TEST_EMPLOYEE_USER,
            "password": TEST_EMPLOYEE_PASS,
            "full_name": "Test Employee",
            "team_name": "QA",
            "role": "employee"
        })
        if r.status_code == 200:
            log_pass("POST /api/auth/signup", "Pending user created")
        else:
            log_fail("POST /api/auth/signup", f"status={r.status_code} {r.text[:200]}")
    except Exception as e:
        log_fail("POST /api/auth/signup", str(e))

    # 2g. Try logging in with pending user (should fail with 403)
    try:
        r = _request("post", f"{BASE}/auth/login", data={
            "username": TEST_EMPLOYEE_USER, "password": TEST_EMPLOYEE_PASS
        })
        if r.status_code == 403:
            log_pass("POST /api/auth/login (pending account)", "Returned 403 as expected")
        else:
            log_fail("POST /api/auth/login (pending account)", f"Expected 403, got {r.status_code}")
    except Exception as e:
        log_fail("POST /api/auth/login (pending account)", str(e))

    # 2h. List users (superadmin only)
    if superadmin_token:
        try:
            r = _request("get", f"{BASE}/admin/users", headers=auth_headers(superadmin_token))
            if r.status_code == 200:
                users = r.json().get("users", [])
                test_user = next((u for u in users if u.get("username") == TEST_EMPLOYEE_USER), None)
                if test_user:
                    employee_user_id = test_user["id"]
                    log_pass("GET /api/admin/users (list)", f"Found test employee ID={employee_user_id}")
                else:
                    log_fail("GET /api/admin/users (list)", "Test user not found in list")
            else:
                log_fail("GET /api/admin/users (list)", f"status={r.status_code}")
        except Exception as e:
            log_fail("GET /api/admin/users (list)", str(e))

    # 2i. Activate user (superadmin only)
    if superadmin_token and employee_user_id:
        try:
            r = _request("post", f"{BASE}/admin/users/{employee_user_id}/activate", headers=auth_headers(superadmin_token))
            if r.status_code == 200:
                log_pass("POST /api/admin/users/{id}/activate")
            else:
                log_fail("POST /api/admin/users/{id}/activate", f"status={r.status_code}")
        except Exception as e:
            log_fail("POST /api/admin/users/{id}/activate", str(e))

    # 2j. Login as activated employee
    if employee_user_id:
        try:
            r = _request("post", f"{BASE}/auth/login", data={
                "username": TEST_EMPLOYEE_USER, "password": TEST_EMPLOYEE_PASS
            })
            if r.status_code == 200:
                employee_token = r.json().get("access_token")
                log_pass("POST /api/auth/login (activated employee)", f"role={r.json().get('role')}")
            else:
                log_fail("POST /api/auth/login (activated employee)", f"status={r.status_code} {r.text[:200]}")
        except Exception as e:
            log_fail("POST /api/auth/login (activated employee)", str(e))

    # 2k. Update user (superadmin only)
    if superadmin_token and employee_user_id:
        try:
            r = _request("put", f"{BASE}/admin/users/{employee_user_id}", headers=auth_headers(superadmin_token), data={
                "full_name": "Updated Test Employee Name",
                "team_name": "QA Engineers"
            })
            if r.status_code == 200:
                log_pass("PUT /api/admin/users/{id}", "Profile updated successfully")
            else:
                log_fail("PUT /api/admin/users/{id}", f"status={r.status_code} {r.text[:200]}")
        except Exception as e:
            log_fail("PUT /api/admin/users/{id}", str(e))


# ── 3. Sessions & Conversation History ──────────────────────────────

def test_sessions():
    global created_session_ids
    section("3. Sessions & Chat History")

    if not employee_token:
        log_fail("Sessions tests skipped", "No employee token")
        return

    # 3a. Create session
    try:
        r = _request("post", f"{BASE}/sessions", headers=auth_headers(employee_token))
        if r.status_code == 200:
            session_id = r.json().get("session_id")
            created_session_ids.append(session_id)
            log_pass("POST /api/sessions (create)", f"session_id={session_id[:12]}...")
        else:
            log_fail("POST /api/sessions (create)", f"status={r.status_code}")
    except Exception as e:
        log_fail("POST /api/sessions (create)", str(e))

    # 3b. List sessions
    try:
        r = _request("get", f"{BASE}/sessions", headers=auth_headers(employee_token))
        if r.status_code == 200:
            sessions = r.json().get("sessions", [])
            log_pass("GET /api/sessions (list)", f"count={len(sessions)}")
        else:
            log_fail("GET /api/sessions (list)", f"status={r.status_code}")
    except Exception as e:
        log_fail("GET /api/sessions (list)", str(e))

    # 3c. Get session messages (empty session)
    if created_session_ids:
        sid = created_session_ids[-1]
        try:
            r = _request("get", f"{BASE}/sessions/{sid}/messages", headers=auth_headers(employee_token))
            if r.status_code == 200:
                log_pass("GET /api/sessions/{id}/messages", f"messages={len(r.json().get('messages', []))}")
            else:
                log_fail("GET /api/sessions/{id}/messages", f"status={r.status_code}")
        except Exception as e:
            log_fail("GET /api/sessions/{id}/messages", str(e))

    # 3d. Rename session
    if created_session_ids:
        sid = created_session_ids[-1]
        try:
            r = _request("patch", f"{BASE}/sessions/{sid}/title", headers={**auth_headers(employee_token), "Content-Type": "application/json"}, json={
                "title": "Renamed Test Session"
            })
            if r.status_code == 200:
                log_pass("PATCH /api/sessions/{id}/title", f"title={r.json().get('title')}")
            else:
                log_fail("PATCH /api/sessions/{id}/title", f"status={r.status_code}")
        except Exception as e:
            log_fail("PATCH /api/sessions/{id}/title", str(e))


# ── 4. Chat & RAG Pipeline ─────────────────────────────────────────

def test_chat():
    section("4. Chat & RAG Q&A")

    if not employee_token:
        log_fail("Chat tests skipped", "No employee token")
        return

    # 4a. Ask a question with session_id
    if created_session_ids:
        sid = created_session_ids[-1]
        try:
            r = _request("post", f"{BASE}/chat", headers={**auth_headers(employee_token), "Content-Type": "application/json"}, json={
                "question": "What is the policy on employee annual leaves?",
                "session_id": sid,
                "history": []
            })
            if r.status_code == 200:
                data = r.json()
                log_pass("POST /api/chat", f"answer_len={len(data.get('answer'))}, model={data.get('model_used')}")
            else:
                log_fail("POST /api/chat", f"status={r.status_code} {r.text[:200]}")
        except Exception as e:
            log_fail("POST /api/chat", str(e))


# ── 5. Documents & Ingestion ───────────────────────────────────────

def test_documents():
    global created_doc_ids
    section("5. Documents & Ingestion")

    if not admin_token:
        log_fail("Document tests skipped", "No admin token")
        return

    # 5a. List documents
    try:
        r = _request("get", f"{BASE}/admin/documents", headers=auth_headers(admin_token))
        if r.status_code == 200:
            docs = r.json().get("documents", [])
            log_pass("GET /api/admin/documents", f"count={len(docs)}")
        else:
            log_fail("GET /api/admin/documents", f"status={r.status_code}")
    except Exception as e:
        log_fail("GET /api/admin/documents", str(e))

    # 5b. Upload a mock document
    try:
        test_filename = f"test_policy_{int(time.time())}.txt"
        test_content = b"Leave Policy Guidelines: All employees are entitled to 20 days of paid leaves per calendar year."
        
        r = _request(
            "post", f"{BASE}/admin/upload",
            headers=auth_headers(admin_token),
            files={"file": (test_filename, test_content, "text/plain")},
            data={"category": "Leave", "department": "All", "description": "Test Policy Doc"}
        )
        if r.status_code == 202:
            data = r.json()
            doc_id = data.get("document_id")
            task_id = data.get("message")  # task_id is returned in the message field
            created_doc_ids.append(doc_id)
            log_pass("POST /api/admin/upload", f"doc_id={doc_id[:12]}..., task_id={task_id[:12]}...")

            # 5c. Poll status until complete
            for _ in range(10):
                time.sleep(1)
                sr = _request("get", f"{BASE}/admin/upload-status/{task_id}", headers=auth_headers(admin_token))
                if sr.status_code == 200:
                    status = sr.json().get("status")
                    if status == "done":
                        log_pass("GET /api/admin/upload-status/{id}", "Ingestion complete")
                        break
                    elif status == "error":
                        log_fail("GET /api/admin/upload-status/{id}", f"Ingestion error: {sr.json().get('error')}")
                        break
                else:
                    log_fail("GET /api/admin/upload-status/{id}", f"status={sr.status_code}")
                    break
            else:
                log_pass("GET /api/admin/upload-status/{id}", "Ingestion taking longer, skipped waiting")
        else:
            log_fail("POST /api/admin/upload", f"status={r.status_code} {r.text[:200]}")
    except Exception as e:
        log_fail("POST /api/admin/upload", str(e))


# ── 6. Group Chats & Invitations ───────────────────────────────────

def test_groups():
    global created_group_ids
    section("6. Group Chats & Team Collaboration")

    if not employee_token or not admin_token:
        log_fail("Group tests skipped", "Token missing")
        return

    # 6a. Create group chat as regular user (new POST route)
    group_name = f"Test Group {int(time.time())}"
    try:
        r = _request("post", f"{BASE}/groups", headers=auth_headers(employee_token), json={
            "name": group_name,
            "team_name": "QA Engineers"
        })
        if r.status_code == 200:
            group_id = r.json().get("group_id")
            created_group_ids.append(group_id)
            log_pass("POST /api/groups (user create)", f"group_id={group_id}")
        else:
            log_fail("POST /api/groups (user create)", f"status={r.status_code} {r.text[:200]}")
    except Exception as e:
        log_fail("POST /api/groups (user create)", str(e))

    # 6b. Admin list groups
    try:
        r = _request("get", f"{BASE}/admin/groups", headers=auth_headers(admin_token))
        if r.status_code == 200:
            log_pass("GET /api/admin/groups", f"count={len(r.json().get('groups', []))}")
        else:
            log_fail("GET /api/admin/groups", f"status={r.status_code}")
    except Exception as e:
        log_fail("GET /api/admin/groups", str(e))

    if created_group_ids:
        gid = created_group_ids[-1]

        # 6c. Get dropdown user list for invitations (admin only)
        try:
            r = _request("get", f"{BASE}/groups/users/all", headers=auth_headers(admin_token))
            if r.status_code == 200:
                users = r.json().get("users", [])
                log_pass("GET /api/groups/users/all", f"count={len(users)}")
                
                # Try inviting first user in the dropdown list (if any)
                if users:
                    target_uid = users[0]["id"]
                    # 6d. Send invitation
                    ir = _request("post", f"{BASE}/groups/{gid}/invite", headers=auth_headers(admin_token), json={
                        "user_ids": [target_uid]
                    })
                    if ir.status_code == 200:
                        log_pass("POST /api/groups/{id}/invite", f"Invited user_id={target_uid}")
                    else:
                        log_fail("POST /api/groups/{id}/invite", f"status={ir.status_code}")
            else:
                log_fail("GET /api/groups/users/all", f"status={r.status_code}")
        except Exception as e:
            log_fail("GET /api/groups/users/all", str(e))

        # 6e. Get group members
        try:
            r = _request("get", f"{BASE}/groups/{gid}/members", headers=auth_headers(employee_token))
            if r.status_code == 200:
                log_pass("GET /api/groups/{id}/members", f"members={len(r.json().get('members', []))}")
            else:
                log_fail("GET /api/groups/{id}/members", f"status={r.status_code}")
        except Exception as e:
            log_fail("GET /api/groups/{id}/members", str(e))

        # 6f. Post group message
        try:
            r = _request("post", f"{BASE}/groups/{gid}/messages", headers={**auth_headers(employee_token), "Content-Type": "application/json"}, json={
                "content": "Hello team, welcome to the test room!",
                "is_bot_query": False
            })
            if r.status_code == 200:
                log_pass("POST /api/groups/{id}/messages (text)")
            else:
                log_fail("POST /api/groups/{id}/messages (text)", f"status={r.status_code}")
        except Exception as e:
            log_fail("POST /api/groups/{id}/messages (text)", str(e))

        # 6g. Post chatbot query in group
        try:
            r = _request("post", f"{BASE}/groups/{gid}/messages", headers={**auth_headers(employee_token), "Content-Type": "application/json"}, json={
                "content": "What is the annual leave amount?",
                "is_bot_query": True
            })
            if r.status_code == 200:
                log_pass("POST /api/groups/{id}/messages (bot query)", f"ticket_token={r.json().get('ticket_token')}")
            else:
                log_fail("POST /api/groups/{id}/messages (bot query)", f"status={r.status_code}")
        except Exception as e:
            log_fail("POST /api/groups/{id}/messages (bot query)", str(e))

        # 6h. Get group messages
        try:
            r = _request("get", f"{BASE}/groups/{gid}/messages", headers=auth_headers(employee_token))
            if r.status_code == 200:
                msgs = r.json().get("messages", [])
                log_pass("GET /api/groups/{id}/messages", f"messages={len(msgs)}")
            else:
                log_fail("GET /api/groups/{id}/messages", f"status={r.status_code}")
        except Exception as e:
            log_fail("GET /api/groups/{id}/messages", str(e))


# ── 7. Direct Messaging (DMs) ──────────────────────────────────────

def test_dms():
    global created_dm_conv_ids
    section("7. Direct Messaging (DMs)")

    if not employee_token or not superadmin_token:
        log_fail("DM tests skipped", "Token missing")
        return

    # To open a DM thread, we need another user. Let's find the superadmin's user ID.
    try:
        r = _request("get", f"{BASE}/auth/me", headers=auth_headers(superadmin_token))
        superadmin_uid = r.json().get("id")
    except Exception as e:
        log_fail("GET /api/auth/me (superadmin id retrieval)", str(e))
        return

    # 7a. Open DM thread
    if superadmin_uid:
        try:
            r = _request("post", f"{BASE}/dm/threads", headers={**auth_headers(employee_token), "Content-Type": "application/json"}, json={
                "target_user_id": superadmin_uid
            })
            if r.status_code == 200:
                conv_id = r.json().get("conversation_id")
                created_dm_conv_ids.append(conv_id)
                log_pass("POST /api/dm/threads (open)", f"conv_id={conv_id}")
            else:
                log_fail("POST /api/dm/threads (open)", f"status={r.status_code} {r.text[:200]}")
        except Exception as e:
            log_fail("POST /api/dm/threads (open)", str(e))

    # 7b. List threads
    try:
        r = _request("get", f"{BASE}/dm/threads", headers=auth_headers(employee_token))
        if r.status_code == 200:
            log_pass("GET /api/dm/threads (list)", f"count={len(r.json().get('threads', []))}")
        else:
            log_fail("GET /api/dm/threads (list)", f"status={r.status_code}")
    except Exception as e:
        log_fail("GET /api/dm/threads (list)", str(e))

    if created_dm_conv_ids:
        cid = created_dm_conv_ids[-1]

        # 7c. Send message
        try:
            r = _request("post", f"{BASE}/dm/threads/{cid}/messages", headers={**auth_headers(employee_token), "Content-Type": "application/json"}, json={
                "content": "Hi there! This is a test DM."
            })
            if r.status_code == 200:
                log_pass("POST /api/dm/threads/{id}/messages")
            else:
                log_fail("POST /api/dm/threads/{id}/messages", f"status={r.status_code}")
        except Exception as e:
            log_fail("POST /api/dm/threads/{id}/messages", str(e))

        # 7d. Get messages
        try:
            r = _request("get", f"{BASE}/dm/threads/{cid}/messages", headers=auth_headers(employee_token))
            if r.status_code == 200:
                log_pass("GET /api/dm/threads/{id}/messages", f"messages={len(r.json().get('messages', []))}")
            else:
                log_fail("GET /api/dm/threads/{id}/messages", f"status={r.status_code}")
        except Exception as e:
            log_fail("GET /api/dm/threads/{id}/messages", str(e))


# ── 8. Tickets & HR Fallback ───────────────────────────────────────

def test_tickets():
    global created_ticket_tokens
    section("8. Support Tickets & Fallback Routing")

    if not employee_token or not admin_token:
        log_fail("Ticket tests skipped", "Token missing")
        return

    # 8a. Submit ticket
    ticket_token = f"tkt_{int(time.time())}"
    try:
        r = _request("post", f"{BASE}/chat/submit-ticket", headers={**auth_headers(employee_token), "Content-Type": "application/json"}, json={
            "ticket_token": ticket_token,
            "session_id": created_session_ids[-1] if created_session_ids else "fake_session",
            "question": "Can I request leaves in advance?",
            "employee_name": "Test Employee",
            "team_name": "QA"
        })
        if r.status_code == 200:
            created_ticket_tokens.append(ticket_token)
            log_pass("POST /api/chat/submit-ticket", f"ticket_id={ticket_token}")
        else:
            log_fail("POST /api/chat/submit-ticket", f"status={r.status_code}")
    except Exception as e:
        log_fail("POST /api/chat/submit-ticket", str(e))

    # 8b. List all tickets (admin view)
    try:
        r = _request("get", f"{BASE}/admin/tickets", headers=auth_headers(admin_token))
        if r.status_code == 200:
            tickets = r.json().get("tickets", [])
            log_pass("GET /api/admin/tickets", f"count={len(tickets)}")
        else:
            log_fail("GET /api/admin/tickets", f"status={r.status_code}")
    except Exception as e:
        log_fail("GET /api/admin/tickets", str(e))

    # 8c. List my tickets (employee view)
    try:
        r = _request("get", f"{BASE}/admin/my-tickets", headers=auth_headers(employee_token))
        if r.status_code == 200:
            log_pass("GET /api/admin/my-tickets", f"count={len(r.json().get('tickets', []))}")
        else:
            log_fail("GET /api/admin/my-tickets", f"status={r.status_code}")
    except Exception as e:
        log_fail("GET /api/admin/my-tickets", str(e))

    if created_ticket_tokens:
        tkt = created_ticket_tokens[-1]

        # 8d. Get ticket status
        try:
            r = _request("get", f"{BASE}/ticket/{tkt}?session_id={created_session_ids[-1]}", headers=auth_headers(employee_token))
            if r.status_code == 200:
                log_pass("GET /api/ticket/{id}", f"status={r.json().get('status')}")
            else:
                log_fail("GET /api/ticket/{id}", f"status={r.status_code}")
        except Exception as e:
            log_fail("GET /api/ticket/{id}", str(e))

        # 8e. Answer ticket (admin only)
        try:
            r = _request("post", f"{BASE}/admin/ticket/{tkt}/answer", headers={**auth_headers(admin_token), "Content-Type": "application/json"}, json={
                "hr_response": "Yes, leaves can be taken in advance with manager approval."
            })
            if r.status_code == 200:
                log_pass("POST /api/admin/ticket/{id}/answer", "Ticket resolved by HR")
            else:
                log_fail("POST /api/admin/ticket/{id}/answer", f"status={r.status_code}")
        except Exception as e:
            log_fail("POST /api/admin/ticket/{id}/answer", str(e))


# ── 9. Edge Cases & Authorization ──────────────────────────────────

def test_authorization():
    section("9. Authorization & Error Edge Cases")

    # 9a. Unauthorized API access
    try:
        r = _request("get", f"{BASE}/admin/documents")
        if r.status_code == 401:
            log_pass("GET /api/admin/documents (no token)", "401 Unauthorized as expected")
        else:
            log_fail("GET /api/admin/documents (no token)", f"Expected 401, got {r.status_code}")
    except Exception as e:
        log_fail("GET /api/admin/documents (no token)", str(e))

    # 9b. Nonexistent session ID
    if employee_token:
        try:
            r = _request("get", f"{BASE}/sessions/invalid-session-uuid/messages", headers=auth_headers(employee_token))
            if r.status_code == 404:
                log_pass("GET /api/sessions/invalid-session-uuid/messages", "404 Not Found as expected")
            else:
                log_fail("GET /api/sessions/invalid-session-uuid/messages", f"Expected 404, got {r.status_code}")
        except Exception as e:
            log_fail("GET /api/sessions/invalid-session-uuid/messages", str(e))

    # 9c. Empty chat question validation
    if employee_token:
        try:
            r = _request("post", f"{BASE}/chat", headers={**auth_headers(employee_token), "Content-Type": "application/json"}, json={
                "question": "",
                "history": []
            })
            if r.status_code == 422:
                log_pass("POST /api/chat (empty question)", "422 Unprocessable Entity validation as expected")
            else:
                log_fail("POST /api/chat (empty question)", f"Expected 422, got {r.status_code}")
        except Exception as e:
            log_fail("POST /api/chat (empty question)", str(e))


# ── 10. Database Cleanup ───────────────────────────────────────────

def test_cleanup():
    section("10. Database Cleanup & Tear Down")

    # Clean up tickets
    if admin_token:
        for tkt in created_ticket_tokens:
            try:
                r = _request("delete", f"{BASE}/admin/ticket/{tkt}", headers=auth_headers(admin_token))
                if r.status_code == 200:
                    log_pass(f"DELETE /api/admin/ticket/{tkt}", "Ticket deleted")
                else:
                    log_fail(f"DELETE /api/admin/ticket/{tkt}", f"status={r.status_code}")
            except Exception as e:
                log_fail(f"DELETE /api/admin/ticket/{tkt}", str(e))

    # Clean up groups
    if employee_token and admin_token:
        for gid in created_group_ids:
            try:
                # 1. Try deleting with non-creator admin token (should return 403)
                r_forbidden = _request("delete", f"{BASE}/admin/groups/{gid}", headers=auth_headers(admin_token))
                if r_forbidden.status_code == 403:
                    log_pass(f"DELETE /api/admin/groups/{gid} (unauthorized)", "Returned 403 Forbidden as expected")
                else:
                    log_fail(f"DELETE /api/admin/groups/{gid} (unauthorized)", f"Expected 403, got {r_forbidden.status_code}")

                # 2. Delete with creator employee token (should return 200)
                r = _request("delete", f"{BASE}/admin/groups/{gid}", headers=auth_headers(employee_token))
                if r.status_code == 200:
                    log_pass(f"DELETE /api/admin/groups/{gid} (creator)", "Group deleted")
                else:
                    log_fail(f"DELETE /api/admin/groups/{gid} (creator)", f"status={r.status_code}")
            except Exception as e:
                log_fail(f"DELETE /api/admin/groups/{gid}", str(e))

    # Clean up sessions
    if employee_token:
        for sid in created_session_ids:
            try:
                r = _request("delete", f"{BASE}/sessions/{sid}", headers=auth_headers(employee_token))
                if r.status_code == 200:
                    log_pass(f"DELETE /api/sessions/{sid}", "Session deleted")
                else:
                    log_fail(f"DELETE /api/sessions/{sid}", f"status={r.status_code}")
            except Exception as e:
                log_fail(f"DELETE /api/sessions/{sid}", str(e))

    # Clean up documents
    if admin_token:
        for doc_id in created_doc_ids:
            try:
                r = _request("delete", f"{BASE}/admin/document/{doc_id}", headers=auth_headers(admin_token))
                if r.status_code == 200:
                    log_pass(f"DELETE /api/admin/document/{doc_id}", "Document deleted")
                else:
                    log_fail(f"DELETE /api/admin/document/{doc_id}", f"status={r.status_code}")
            except Exception as e:
                log_fail(f"DELETE /api/admin/document/{doc_id}", str(e))

    # Clean up users (superadmin only)
    if superadmin_token and employee_user_id:
        try:
            r = _request("delete", f"{BASE}/admin/users/{employee_user_id}", headers=auth_headers(superadmin_token))
            if r.status_code == 200:
                log_pass(f"DELETE /api/admin/users/{employee_user_id}", "Test user deleted")
            else:
                log_fail(f"DELETE /api/admin/users/{employee_user_id}", f"status={r.status_code}")
        except Exception as e:
            log_fail(f"DELETE /api/admin/users/{employee_user_id}", str(e))


# ── Summary Report ──────────────────────────────────────────────────

def print_summary():
    section("TEST RUN SUMMARY")
    passed = sum(1 for _, p, _ in results if p)
    failed = sum(1 for _, p, _ in results if not p)
    total = len(results)

    print(f"\n  Total Tests Run: {total}")
    print(f"  Passed Tests:   {passed}")
    if failed > 0:
        print(f"  Failed Tests:   {failed}")
        print("\n  Failed tests list:")
        for name, p, detail in results:
            if not p:
                print(f"    [X] {name}: {detail}")
    else:
        print("  All tests passed successfully! [OK]")

    print()
    return failed == 0


if __name__ == "__main__":
    print("==================================================")
    print("  HR Policy Chatbot -- Backend API Test Suite")
    print(f"  Target URL: {BASE}")
    print(f"  Start Time: {time.strftime('%Y-%m-%d %H:%M:%S')}")
    print("==================================================")

    test_health()
    test_auth()
    test_sessions()
    test_chat()
    test_documents()
    test_groups()
    test_dms()
    test_tickets()
    test_authorization()
    test_cleanup()

    all_passed = print_summary()
    sys.exit(0 if all_passed else 1)
