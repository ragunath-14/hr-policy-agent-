"""
Direct Messages (DM) router — private 1-on-1 conversations between any two users.
"""
from fastapi import APIRouter, HTTPException, Depends
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError

from services.auth_service import decode_token
from models.schemas import SendDMRequest, OpenDMRequest
from db.database import (
    get_or_create_dm_thread,
    send_direct_message,
    get_dm_messages,
    list_dm_threads_for_user,
    is_dm_participant,
    get_user_by_id,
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


@router.get("/threads")
async def list_threads(current_user: dict = Depends(_require_user)):
    """List all DM threads for the current user, ordered by most recent activity."""
    threads = await list_dm_threads_for_user(current_user["user_id"])
    return {"threads": threads}


@router.post("/threads")
async def open_thread(
    payload: OpenDMRequest,
    current_user: dict = Depends(_require_user),
):
    """Start or retrieve a DM thread with another user."""
    me = current_user["user_id"]
    target = payload.target_user_id

    if me == target:
        raise HTTPException(status_code=400, detail="Cannot start a DM with yourself")

    # Verify target user exists
    other = await get_user_by_id(target)
    if not other:
        raise HTTPException(status_code=404, detail="Target user not found")

    conv_id = await get_or_create_dm_thread(me, target)
    return {
        "conversation_id": conv_id,
        "other_user": {
            "id": other["id"],
            "username": other["username"],
            "full_name": other.get("full_name", ""),
            "role": other["role"],
        },
    }


@router.get("/threads/{conv_id}/messages")
async def get_thread_messages(
    conv_id: int,
    current_user: dict = Depends(_require_user),
):
    """Get all messages in a DM thread. Only participants can access."""
    if not await is_dm_participant(conv_id, current_user["user_id"]):
        raise HTTPException(status_code=403, detail="Not a participant in this conversation")
    messages = await get_dm_messages(conv_id)
    return {"messages": messages}


@router.post("/threads/{conv_id}/messages")
async def send_message(
    conv_id: int,
    payload: SendDMRequest,
    current_user: dict = Depends(_require_user),
):
    """Send a message in a DM thread. Only participants can send."""
    if not await is_dm_participant(conv_id, current_user["user_id"]):
        raise HTTPException(status_code=403, detail="Not a participant in this conversation")

    await send_direct_message(
        conv_id=conv_id,
        sender_id=current_user["user_id"],
        sender_username=current_user.get("username", ""),
        sender_full_name=current_user.get("full_name", ""),
        content=payload.content,
    )
    return {"success": True, "message": "Message sent"}
