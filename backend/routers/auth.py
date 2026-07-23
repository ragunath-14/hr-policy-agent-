"""
Unified auth router — handles login & signup for all roles.
"""
from fastapi import APIRouter, HTTPException, Request, Depends
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError

from models.schemas import SignupRequest
from services.auth_service import verify_password, create_access_token, decode_token, hash_password
from services.rate_limiter import rate_limit_login
from db.database import (
    get_user_by_username, create_admin_user, get_user_by_id,
)

router = APIRouter()

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

SELF_ASSIGNABLE_ROLES = {"employee", "admin"}


# ── Dependency helpers ───────────────────────────────────────────

async def get_current_user(token: str = Depends(oauth2_scheme)):
    """Validate Bearer JWT and return user payload dict."""
    try:
        payload = decode_token(token)
        user_id = payload.get("user_id")
        username: str = payload.get("sub")
        if not username:
            raise HTTPException(status_code=401, detail="Invalid token payload")
        return {
            "user_id": user_id,
            "username": username,
            "role": payload.get("role", "employee"),
            "full_name": payload.get("full_name", ""),
            "team_name": payload.get("team_name", ""),
        }
    except JWTError:
        raise HTTPException(status_code=401, detail="Could not validate credentials — please log in again")


async def require_admin(current_user: dict = Depends(get_current_user)):
    """Allow admin or super_admin."""
    if current_user.get("role") not in ("admin", "super_admin"):
        raise HTTPException(status_code=403, detail="Admin role required")
    return current_user


async def require_super_admin(current_user: dict = Depends(get_current_user)):
    """Allow only super_admin."""
    if current_user.get("role") != "super_admin":
        raise HTTPException(status_code=403, detail="Super Admin role required")
    return current_user


# ── Routes ───────────────────────────────────────────────────────

@router.post("/login")
async def login(request: Request, form_data: OAuth2PasswordRequestForm = Depends()):
    """Authenticate any user and return a JWT access token."""
    rate_limit_login(request)

    user = await get_user_by_username(form_data.username)
    if not user or not verify_password(form_data.password, user["hashed_password"]):
        raise HTTPException(status_code=401, detail="Incorrect username or password")

    if not user.get("is_active", 1):
        raise HTTPException(
            status_code=403,
            detail="Your account is pending approval by a Super Admin. Please wait."
        )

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
        "user_id": user["id"],
        "username": user["username"],
        "full_name": user.get("full_name", ""),
        "team_name": user.get("team_name", ""),
        "role": user["role"],
    }


@router.post("/signup")
async def signup(payload: SignupRequest):
    """
    Self-registration endpoint.
    Creates a pending account (is_active=0) that a Super Admin must activate.
    """
    # Validate role — users cannot self-assign super_admin
    if payload.role not in SELF_ASSIGNABLE_ROLES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid role '{payload.role}'. Allowed: {', '.join(SELF_ASSIGNABLE_ROLES)}"
        )

    if await get_user_by_username(payload.username):
        raise HTTPException(
            status_code=400,
            detail=f"Username '{payload.username}' is already taken"
        )

    await create_admin_user(
        username=payload.username,
        hashed_password=hash_password(payload.password),
        role=payload.role,
        full_name=payload.full_name,
        team_name=payload.team_name,
        is_active=0,   # pending — requires super_admin approval
    )
    return {
        "success": True,
        "message": "Account created. Please wait for a Super Admin to activate your account before logging in."
    }


@router.post("/verify")
async def verify_token_endpoint(current_user: dict = Depends(get_current_user)):
    """Verify if a JWT token is still valid."""
    return {
        "success": True,
        "user_id": current_user["user_id"],
        "username": current_user["username"],
        "role": current_user["role"],
        "full_name": current_user.get("full_name", ""),
        "team_name": current_user.get("team_name", ""),
    }


@router.get("/me")
async def get_me(current_user: dict = Depends(get_current_user)):
    """Return current authenticated user's profile."""
    user = await get_user_by_id(current_user["user_id"])
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return {
        "id": user["id"],
        "username": user["username"],
        "full_name": user.get("full_name", ""),
        "role": user["role"],
        "team_name": user.get("team_name", ""),
        "created_at": user["created_at"],
    }
