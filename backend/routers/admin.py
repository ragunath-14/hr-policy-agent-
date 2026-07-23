import os
import uuid
from fastapi import APIRouter, UploadFile, File, HTTPException, Depends, BackgroundTasks, Form, Request
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError

from models.schemas import UploadResponse, DeleteResponse, TicketAnswer
from ingest.document_loader import load_and_split
from services.vector_store import delete_documents, EMBED_BATCH_SIZE
from services.auth_service import verify_password, create_access_token, decode_token, hash_password
from services.ingestion_jobs import create_job, update_job, fail_job, get_job
from services.rate_limiter import rate_limit_login
from db.database import (
    save_document, get_documents, delete_document, get_document_by_filename,
    get_all_tickets, answer_ticket, get_tickets_for_user,
    get_user_by_username, create_admin_user, get_all_users, delete_user, update_user,
    activate_user, reject_user,
    create_group, get_all_groups, delete_group, get_messages_for_group,
    create_group_with_creator, get_group_by_id, get_ticket_by_id,
    get_documents_for_group,
)

router = APIRouter()

POLICIES_DIR = os.getenv("POLICIES_DIR", "../policies")
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".doc", ".txt"}
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "25"))
MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


# ── Shared auth dependencies ────────────────────────────────────

async def get_current_user(token: str = Depends(oauth2_scheme)):
    """Validate Bearer JWT and return the user payload."""
    try:
        payload = decode_token(token)
        username: str = payload.get("sub")
        if not username:
            raise HTTPException(status_code=401, detail="Invalid token payload")
        return {
            "user_id": payload.get("user_id"),
            "username": username,
            "role": payload.get("role", "employee"),
            "full_name": payload.get("full_name", ""),
            "team_name": payload.get("team_name", ""),
        }
    except JWTError:
        raise HTTPException(status_code=401, detail="Could not validate credentials — please log in again")


async def require_admin(current_user: dict = Depends(get_current_user)):
    """Require admin or super_admin role."""
    if current_user.get("role") not in ("admin", "super_admin"):
        raise HTTPException(status_code=403, detail="Admin role required")
    return current_user


async def require_super_admin(current_user: dict = Depends(get_current_user)):
    """Require super_admin role only."""
    if current_user.get("role") != "super_admin":
        raise HTTPException(status_code=403, detail="Super Admin role required")
    return current_user


# ── Legacy login (kept for backwards compat) ────────────────────

@router.post("/login")
async def login(request: Request, form_data: OAuth2PasswordRequestForm = Depends()):
    """Legacy admin login — same logic as /api/auth/login."""
    rate_limit_login(request)
    user = await get_user_by_username(form_data.username)
    if not user or not verify_password(form_data.password, user["hashed_password"]):
        raise HTTPException(status_code=401, detail="Incorrect username or password")
    if not user.get("is_active", 1):
        raise HTTPException(status_code=403, detail="Account pending activation")
    token = create_access_token(data={
        "sub": user["username"],
        "user_id": user["id"],
        "role": user["role"],
        "full_name": user.get("full_name", ""),
        "team_name": user.get("team_name", ""),
    })
    return {
        "access_token": token,
        "token_type": "bearer",
        "username": user["username"],
        "role": user["role"],
    }


@router.post("/verify")
async def verify_token(current_user: dict = Depends(get_current_user)):
    """Verify if a JWT token is still valid."""
    return {"success": True, "username": current_user["username"], "role": current_user["role"]}


# ── User management (super_admin only) ──────────────────────────

@router.get("/users")
async def list_users(current_user: dict = Depends(require_super_admin)):
    """List all user accounts (super_admin only)."""
    return {"users": await get_all_users()}


@router.post("/users")
async def create_user(
    username: str = Form(...),
    password: str = Form(...),
    full_name: str = Form(""),
    team_name: str = Form(""),
    role: str = Form("employee"),
    current_user: dict = Depends(require_super_admin),
):
    """Create a new user account (super_admin only)."""
    if await get_user_by_username(username):
        raise HTTPException(status_code=400, detail=f"Username '{username}' is already taken")
    await create_admin_user(
        username=username,
        hashed_password=hash_password(password),
        role=role,
        full_name=full_name,
        team_name=team_name,
        is_active=1,
    )
    return {"success": True, "message": f"User '{username}' created successfully"}


@router.post("/users/{user_id}/activate")
async def activate_user_account(user_id: int, current_user: dict = Depends(require_super_admin)):
    """Activate a pending user account (super_admin only)."""
    await activate_user(user_id)
    return {"success": True, "message": f"User {user_id} activated"}


@router.post("/users/{user_id}/reject")
async def reject_user_account(user_id: int, current_user: dict = Depends(require_super_admin)):
    """Reject and delete a pending user account (super_admin only)."""
    await reject_user(user_id)
    return {"success": True, "message": f"User {user_id} rejected and removed"}


@router.delete("/users/{user_id}")
async def remove_user(user_id: int, current_user: dict = Depends(require_super_admin)):
    """Permanently delete a user account (super_admin only)."""
    await delete_user(user_id)
    return {"success": True, "message": f"User {user_id} deleted"}


@router.put("/users/{user_id}")
async def edit_user(
    user_id: int,
    role: str = Form(None),
    full_name: str = Form(None),
    team_name: str = Form(None),
    password: str = Form(None),
    current_user: dict = Depends(require_super_admin),
):
    """Edit a user's role, full name, team, or password (super_admin only)."""
    allowed_roles = {"employee", "admin", "super_admin"}
    if role and role not in allowed_roles:
        raise HTTPException(status_code=400, detail=f"Invalid role. Allowed: {', '.join(allowed_roles)}")
    
    hashed = None
    if password is not None and password.strip() != "":
        if len(password) < 6:
            raise HTTPException(status_code=400, detail="Password must be at least 6 characters long")
        hashed = hash_password(password)

    await update_user(user_id, role=role, full_name=full_name, team_name=team_name, hashed_password=hashed)
    return {"success": True, "message": f"User {user_id} updated"}


# ── Document helpers ─────────────────────────────────────────────

async def _remove_existing_file(doc_id: str):
    """Remove policy file from disk for a document id."""
    for ext in ALLOWED_EXTENSIONS:
        path = os.path.join(POLICIES_DIR, f"{doc_id}{ext}")
        if os.path.exists(path):
            os.remove(path)


async def _run_ingestion(task_id: str, doc_id: str, save_path: str,
                         filename: str, file_size_kb: float,
                         category: str, department: str, description: str = "",
                         group_id: int = None):
    """Background task: split → embed → store document chunks."""
    import asyncio
    loop = asyncio.get_running_loop()

    try:
        await update_job(task_id, "splitting", 10, "Splitting document into chunks…")
        chunks = load_and_split(save_path, filename, category=category, department=department)
        total = len(chunks)

        if total == 0:
            raise ValueError("Document produced no text chunks")

        # Auto-categorize if set to "Auto"
        if category == "Auto":
            await update_job(task_id, "categorizing", 12, "Categorizing document using AI…")
            sample_text = chunks[0].page_content[:1500] if total > 0 else ""
            from services.llm_service import auto_categorize
            category = await auto_categorize(sample_text, description=description)
            print(f"[Ingestion] Automatically categorized '{filename}' as: {category}")
            for doc in chunks:
                doc.metadata["category"] = category

        for doc in chunks:
            doc.metadata["doc_id"] = doc_id

        from services.vector_store import get_vector_store
        vector_store = get_vector_store()
        done = 0

        for start in range(0, total, EMBED_BATCH_SIZE):
            batch = chunks[start:start + EMBED_BATCH_SIZE]
            ids = [f"{doc_id}_{start + i}" for i in range(len(batch))]

            await loop.run_in_executor(
                None, lambda b=batch, i=ids: vector_store.add_documents(documents=b, ids=i)
            )

            done = min(start + len(batch), total)
            pct = 15 + int(70 * done / total)
            await update_job(task_id, "embedding", pct, f"Embedding (chunk {done}/{total})…")

        await update_job(task_id, "saving", 90, "Saving metadata to database…")
        await save_document(doc_id, filename, total, file_size_kb, category, department, description, group_id)

        await update_job(
            task_id, "done", 100,
            f"✅ '{filename}' indexed — {total} chunks ready (Category: {category})",
            total,
        )
    except Exception as e:
        await fail_job(task_id, str(e))
        if os.path.exists(save_path):
            os.remove(save_path)


# ── Documents ────────────────────────────────────────────────────

@router.post("/upload", response_model=UploadResponse, status_code=202)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    category: str = Form("Auto"),
    department: str = Form("All"),
    description: str = Form(""),
    group_id: int = Form(None),
    current_user: dict = Depends(require_admin),
):
    """Upload a policy document and start async background ingestion."""
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type. Allowed: {', '.join(ALLOWED_EXTENSIONS)}",
        )

    content = await file.read()
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=400,
            detail=f"File too large. Maximum size is {MAX_UPLOAD_MB} MB.",
        )

    existing = await get_document_by_filename(file.filename)
    if existing:
        raise HTTPException(
            status_code=400,
            detail="Document with this filename already exists"
        )

    doc_id = str(uuid.uuid4())
    task_id = str(uuid.uuid4())
    os.makedirs(POLICIES_DIR, exist_ok=True)
    save_path = os.path.join(POLICIES_DIR, f"{doc_id}{ext}")

    with open(save_path, "wb") as f:
        f.write(content)

    file_size_kb = len(content) / 1024
    await create_job(task_id)

    background_tasks.add_task(
        _run_ingestion, task_id, doc_id, save_path,
        file.filename, file_size_kb, category, department, description, group_id,
    )

    return UploadResponse(
        success=True,
        document_id=doc_id,
        filename=file.filename,
        chunks_count=0,
        message=task_id,
    )


@router.get("/upload-status/{task_id}")
async def get_upload_status(task_id: str, current_user: dict = Depends(get_current_user)):
    """Poll the live progress of an async ingestion task."""
    job = await get_job(task_id)
    if not job:
        raise HTTPException(status_code=404, detail="Task not found")
    return job


@router.get("/documents")
async def list_documents(current_user: dict = Depends(get_current_user)):
    """List all indexed policy documents."""
    docs = await get_documents()
    return {"documents": docs}


@router.delete("/document/{doc_id}", response_model=DeleteResponse)
async def remove_document(doc_id: str, current_user: dict = Depends(require_admin)):
    """Remove a document from the vector store and database."""
    try:
        delete_documents(doc_id)
        await delete_document(doc_id)
        await _remove_existing_file(doc_id)
        return DeleteResponse(success=True, message="Document deleted successfully.")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete document: {str(e)}")


# ── Tickets ──────────────────────────────────────────────

@router.get("/tickets")
async def list_tickets(current_user: dict = Depends(require_admin)):
    """List all HR fallback tickets (admin + super_admin)."""
    return {"tickets": await get_all_tickets()}


@router.get("/my-tickets")
async def list_my_tickets(current_user: dict = Depends(get_current_user)):
    """List tickets for the currently logged-in employee."""
    user_id = current_user.get("user_id")
    if not user_id:
        return {"tickets": []}
    return {"tickets": await get_tickets_for_user(user_id)}


class TicketAnswerFull(TicketAnswer):
    answer_type: str = "text"   # 'yes' | 'no' | 'text'


@router.post("/ticket/{ticket_id}/answer")
async def answer_hr_ticket(
    ticket_id: str,
    payload: TicketAnswerFull,
    current_user: dict = Depends(require_admin),
):
    """Submit an HR answer to a fallback ticket (Yes / No / custom text)."""
    ticket = await get_ticket_by_id(ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    group_id = ticket.get("group_id")
    if group_id:
        group = await get_group_by_id(group_id)
        if not group:
            raise HTTPException(status_code=404, detail="Group associated with this ticket was not found")
        
        is_creator = False
        if group.get("creator_id") is not None:
            is_creator = group["creator_id"] == current_user["user_id"]
        else:
            is_creator = group.get("created_by") == current_user["username"]
            
        if not is_creator:
            raise HTTPException(
                status_code=403,
                detail=f"Only the admin who created this group chat (@{group.get('created_by')}) can reply to this ticket."
            )

    try:
        await answer_ticket(ticket_id, payload.hr_response, payload.answer_type)
        
        # Post the HR response to the group chat as a bot message so all members see it
        if group_id:
            from db.database import save_group_message
            await save_group_message(
                group_id=group_id,
                user_id=None,
                username="HR Assistant",
                full_name="HR Policy Assistant 🤖",
                content=f"🔔 **Answer for Ticket #{ticket_id} (Question: \"{ticket.get('question')}\")**:\n\n{payload.hr_response}",
            )
            
        return {
            "success": True,
            "message": "Ticket answered successfully",
            "answered_by": current_user["username"],
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to answer ticket: {str(e)}")


@router.delete("/ticket/{ticket_id}", response_model=DeleteResponse)
async def remove_ticket(ticket_id: str, current_user: dict = Depends(require_admin)):
    """Delete a ticket from the database."""
    from db.database import delete_ticket
    try:
        await delete_ticket(ticket_id)
        return DeleteResponse(success=True, message="Ticket deleted successfully.")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete ticket: {str(e)}")


# ── Group Chat (Admin) ────────────────────────────────────────────

@router.get("/groups")
async def list_all_groups(current_user: dict = Depends(require_admin)):
    """List all group chats (admin view)."""
    return {"groups": await get_all_groups()}


@router.post("/groups")
async def create_group_chat(
    name: str = Form(...),
    team_name: str = Form(...),
    current_user: dict = Depends(require_admin),
):
    """Create a new group chat tied to a team (admin only)."""
    if not name.strip() or not team_name.strip():
        raise HTTPException(status_code=400, detail="Group name and team name are required")
    group_id = await create_group_with_creator(
        name=name.strip(),
        team_name=team_name.strip(),
        created_by=current_user["username"],
        creator_id=current_user["user_id"],
    )
    return {"success": True, "group_id": group_id, "message": f"Group '{name}' created"}


@router.delete("/groups/{group_id}")
async def delete_group_chat(group_id: int, current_user: dict = Depends(get_current_user)):
    """Delete a group chat and all its messages (creator or admin/super admin only)."""
    group = await get_group_by_id(group_id)
    if not group:
        raise HTTPException(status_code=404, detail="Group not found")

    is_creator = False
    if group.get("creator_id") is not None:
        is_creator = group["creator_id"] == current_user["user_id"]
    else:
        is_creator = group.get("created_by") == current_user["username"]

    is_super_admin = current_user.get("role") == "super_admin"

    if not is_creator and not is_super_admin:
        raise HTTPException(
            status_code=403,
            detail="Only the group creator or a super admin can delete this group",
        )

    # Clean up all group documents from vector store, DB, and disk
    try:
        docs = await get_documents_for_group(group_id)
        for doc in docs:
            doc_id = doc["id"]
            # Remove from ChromaDB vector store
            try:
                delete_documents(doc_id)
            except Exception:
                pass
            
            # Remove from database
            await delete_document(doc_id)
            
            # Remove file from disk
            for ext in ALLOWED_EXTENSIONS:
                path = os.path.join(POLICIES_DIR, f"{doc_id}{ext}")
                if os.path.exists(path):
                    try:
                        os.remove(path)
                    except Exception:
                        pass
                    break
    except Exception as e:
        print(f"Error cleaning up group documents: {e}")

    await delete_group(group_id)
    return {"success": True, "message": f"Group {group_id} deleted"}


@router.get("/groups/{group_id}/messages")
async def get_group_messages_admin(
    group_id: int,
    current_user: dict = Depends(require_admin),
):
    """Get all messages in a group chat (admin view)."""
    messages = await get_messages_for_group(group_id)
    return {"messages": messages}
