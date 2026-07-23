"""
Groups router — Admin creates groups and invites users.
Regular users (employees) can view their groups, accept/decline invitations,
send messages, and query the chatbot inside a group.
"""
from fastapi import APIRouter, HTTPException, Depends
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError

from services.auth_service import decode_token
from services.vector_store import delete_documents
from models.schemas import SendGroupMessageRequest, InviteUsersRequest, CreateGroupRequest
from db.database import (
    get_groups_for_user, get_all_groups,
    get_messages_for_group, save_group_message,
    get_group_by_id,
    is_group_member, get_group_members,
    create_invitation, get_pending_invitations_for_user,
    accept_invitation, decline_invitation,
    get_all_users, remove_group_member,
    get_documents_for_group, delete_document, create_group_with_creator,
)

router = APIRouter()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


async def _require_user(token: str = Depends(oauth2_scheme)):
    """Validate Bearer JWT and return user payload."""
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
        raise HTTPException(status_code=401, detail="Could not validate credentials")


async def _require_admin(token: str = Depends(oauth2_scheme)):
    """Validate Bearer JWT and require admin or super_admin role."""
    try:
        payload = decode_token(token)
        username: str = payload.get("sub")
        role = payload.get("role", "employee")
        if not username:
            raise HTTPException(status_code=401, detail="Invalid token payload")
        if role not in ("admin", "super_admin"):
            raise HTTPException(status_code=403, detail="Admin role required")
        return {
            "user_id": payload.get("user_id"),
            "username": username,
            "role": role,
            "full_name": payload.get("full_name", ""),
            "team_name": payload.get("team_name", ""),
        }
    except JWTError:
        raise HTTPException(status_code=401, detail="Could not validate credentials")


async def has_group_access(group_id: int, user_id: int, username: str) -> bool:
    group = await get_group_by_id(group_id)
    if not group:
        return False
    is_creator = (group.get("creator_id") == user_id) or (group.get("created_by") == username)
    is_member = await is_group_member(group_id, user_id)
    return is_creator or is_member


# ── List groups ──────────────────────────────────────────────────

@router.get("")
async def list_my_groups(current_user: dict = Depends(_require_user)):
    """List groups for the user where they are members or creators."""
    user_id = current_user.get("user_id")
    username = current_user.get("username")
    groups = await get_groups_for_user(user_id, username)
    return {"groups": groups}


@router.post("")
async def create_user_group(
    payload: CreateGroupRequest,
    current_user: dict = Depends(_require_user),
):
    """Any authenticated user: create a new group chat and auto-join it."""
    if not payload.name.strip() or not payload.team_name.strip():
        raise HTTPException(status_code=400, detail="Group name and team name are required")
    group_id = await create_group_with_creator(
        name=payload.name.strip(),
        team_name=payload.team_name.strip(),
        created_by=current_user["username"],
        creator_id=current_user["user_id"],
    )
    return {"success": True, "group_id": group_id, "message": f"Group '{payload.name}' created"}


# ── Admin: invite users to a group ──────────────────────────────

@router.post("/{group_id}/invite")
async def invite_users(
    group_id: int,
    payload: InviteUsersRequest,
    current_user: dict = Depends(_require_admin),
):
    """Admin-only: invite specific users to a group."""
    group = await get_group_by_id(group_id)
    if not group:
        raise HTTPException(status_code=404, detail="Group not found")

    results = []
    for uid in payload.user_ids:
        inv_id = await create_invitation(
            group_id=group_id,
            user_id=uid,
            invited_by=current_user["username"],
        )
        if inv_id == -1:
            results.append({"user_id": uid, "status": "already_invited"})
        else:
            results.append({"user_id": uid, "status": "invited", "invitation_id": inv_id})

    return {"success": True, "results": results}


# ── Invitations (any user) ────────────────────────────────────────

@router.get("/invitations")
async def list_invitations(current_user: dict = Depends(_require_user)):
    """List pending group invitations for the current user."""
    invitations = await get_pending_invitations_for_user(current_user["user_id"])
    return {"invitations": invitations}


@router.post("/invitations/{inv_id}/accept")
async def accept_group_invitation(
    inv_id: int,
    current_user: dict = Depends(_require_user),
):
    """Accept a pending group invitation."""
    ok = await accept_invitation(inv_id, current_user["user_id"])
    if not ok:
        raise HTTPException(status_code=404, detail="Invitation not found or already handled")
    return {"success": True, "message": "Invitation accepted — you are now a member"}


@router.post("/invitations/{inv_id}/decline")
async def decline_group_invitation(
    inv_id: int,
    current_user: dict = Depends(_require_user),
):
    """Decline a pending group invitation."""
    ok = await decline_invitation(inv_id, current_user["user_id"])
    if not ok:
        raise HTTPException(status_code=404, detail="Invitation not found or already handled")
    return {"success": True, "message": "Invitation declined"}


# ── Group members ─────────────────────────────────────────────────

@router.get("/{group_id}/members")
async def list_group_members(
    group_id: int,
    current_user: dict = Depends(_require_user),
):
    """List all accepted members of a group."""
    user_id = current_user.get("user_id")
    username = current_user.get("username")

    if not await has_group_access(group_id, user_id, username):
        raise HTTPException(status_code=403, detail="You are not a member of this group")

    members = await get_group_members(group_id)
    return {"members": members}


# ── List all application users (for admin invite dropdown) ────────

@router.get("/users/all")
async def list_all_app_users(current_user: dict = Depends(_require_admin)):
    """Admin-only: return all active users for the invite dropdown."""
    users = await get_all_users()
    me = current_user.get("user_id")
    return {
        "users": [
            {
                "id": u["id"],
                "username": u["username"],
                "full_name": u["full_name"],
                "role": u["role"],
                "team_name": u["team_name"],
            }
            for u in users
            if u["id"] != me and u.get("is_active", 1)
        ]
    }


# ── Messages ──────────────────────────────────────────────────────

@router.get("/{group_id}/messages")
async def list_group_messages(
    group_id: int,
    current_user: dict = Depends(_require_user),
):
    """Get messages for a group. User only sees their own conversation with the bot (individual screen)."""
    user_id = current_user.get("user_id")
    username = current_user.get("username")

    if not await has_group_access(group_id, user_id, username):
        raise HTTPException(status_code=403, detail="You are not a member of this group")

    messages = await get_messages_for_group(group_id)
    return {"messages": messages}


@router.post("/{group_id}/messages")
async def post_group_message(
    group_id: int,
    payload: SendGroupMessageRequest,
    current_user: dict = Depends(_require_user),
):
    """Post a message or chatbot query to a group. Must be a member."""
    user_id = current_user.get("user_id")
    username = current_user.get("username")

    if not await has_group_access(group_id, user_id, username):
        raise HTTPException(status_code=403, detail="You are not a member of this group")

    # Save user's message
    await save_group_message(
        group_id=group_id,
        user_id=user_id,
        username=current_user.get("username", ""),
        full_name=current_user.get("full_name", ""),
        content=payload.content,
    )

    # If it's a chatbot query, call RAG and post the answer too
    if payload.is_bot_query:
        try:
            import re
            TICKET_PATTERN = re.compile(r"#([a-fA-F0-9]{12})")
            ticket_match = TICKET_PATTERN.search(payload.content)
            
            bot_answer = None
            if ticket_match:
                ticket_id = ticket_match.group(1)
                from db.database import get_ticket_by_id, mark_ticket_viewed
                ticket = await get_ticket_by_id(ticket_id)
                if ticket and ticket.get("group_id") == group_id:
                    if ticket["status"] == "closed":
                        bot_answer = f"**Status for Ticket #{ticket_id} (Closed):**\n\n{ticket['hr_response']}"
                        if not ticket.get("employee_viewed", 0):
                            await mark_ticket_viewed(ticket_id)
                    else:
                        bot_answer = (
                            f"**Status for Ticket #{ticket_id} (Open):**\n\n"
                            "Your question is still pending review by HR. We will update it soon!"
                        )

            if bot_answer is None:
                from services.rag_service import answer_question
                result = await answer_question(question=payload.content, history=[], group_id=group_id)
                bot_answer = result.get("answer", "I could not find an answer.")
                # ticket_token is returned but NOT saved to DB yet.
                # The frontend will show an approval card and only call
                # /api/chat/submit-ticket if the user confirms.
        except Exception as e:
            bot_answer = f"⚠️ Chatbot error: {str(e)}"

        await save_group_message(
            group_id=group_id,
            user_id=user_id,
            username="HR Assistant",
            full_name="HR Policy Assistant 🤖",
            content=bot_answer,
        )
        return {
            "success": True,
            "message": "Query sent",
            "bot_answer": bot_answer,
            "ticket_token": result.get("ticket_token") if 'result' in locals() and isinstance(result, dict) else None
        }

    return {"success": True, "message": "Message posted"}


@router.delete("/{group_id}/members/{user_id}")
async def remove_member(
    group_id: int,
    user_id: int,
    current_user: dict = Depends(_require_user),
):
    """Remove a user from a group. Only the group creator or admin can perform this."""
    group = await get_group_by_id(group_id)
    if not group:
        raise HTTPException(status_code=404, detail="Group not found")
        
    is_creator = False
    if group.get("creator_id") is not None:
        is_creator = group["creator_id"] == current_user["user_id"]
    else:
        is_creator = group.get("created_by") == current_user["username"]
        
    is_admin = current_user.get("role") in ("admin", "super_admin")
    if not is_creator and not is_admin:
        raise HTTPException(status_code=403, detail="Only the group creator or admin can remove members")
        
    if user_id == current_user["user_id"]:
        raise HTTPException(status_code=400, detail="You cannot remove yourself from the group")
        
    ok = await remove_group_member(group_id, user_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Member not found in group")
        
    return {"success": True, "message": "Member removed from group"}


@router.get("/{group_id}/documents")
async def list_group_documents(
    group_id: int,
    current_user: dict = Depends(_require_user),
):
    """Retrieve all documents scoped to this group. Accessible to group members only."""
    group = await get_group_by_id(group_id)
    if not group:
        raise HTTPException(status_code=404, detail="Group not found")

    user_id = current_user.get("user_id")
    username = current_user.get("username")

    if not await has_group_access(group_id, user_id, username):
        raise HTTPException(status_code=403, detail="Not authorized: you must be a member of this group")

    docs = await get_documents_for_group(group_id)
    return {"success": True, "documents": docs}


@router.delete("/{group_id}/documents/{doc_id}")
async def delete_group_document(
    group_id: int,
    doc_id: str,
    current_user: dict = Depends(_require_user),
):
    """Delete a document from this group. Only the group creator can do this."""
    import os

    group = await get_group_by_id(group_id)
    if not group:
        raise HTTPException(status_code=404, detail="Group not found")

    # Verify the caller is the group creator
    user_id = current_user.get("user_id")
    username = current_user.get("username")
    is_creator = (
        (group.get("creator_id") is not None and group["creator_id"] == user_id)
        or (group.get("created_by") and group["created_by"] == username)
    )
    is_admin = current_user.get("role") in ("admin", "super_admin")

    if not is_creator and not is_admin:
        raise HTTPException(
            status_code=403,
            detail="Only the group creator or an admin can delete group documents",
        )

    # Remove from ChromaDB vector store
    try:
        delete_documents(doc_id)
    except Exception:
        pass  # Non-fatal: vector store may already be clean

    # Remove from database
    await delete_document(doc_id)

    # Remove file from disk
    POLICIES_DIR = os.getenv("POLICIES_DIR", "../policies")
    ALLOWED_EXTENSIONS = {".pdf", ".docx", ".doc", ".txt"}
    for ext in ALLOWED_EXTENSIONS:
        path = os.path.join(POLICIES_DIR, f"{doc_id}{ext}")
        if os.path.exists(path):
            os.remove(path)
            break

    return {"success": True, "message": "Document deleted successfully"}
