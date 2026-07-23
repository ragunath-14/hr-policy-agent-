import uuid
import re
from fastapi import APIRouter, HTTPException, Request, Query
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError

from models.schemas import ChatRequest, ChatResponse, SubmitTicketRequest
from services.rag_service import answer_question
from services.rate_limiter import rate_limit_chat
from services.auth_service import decode_token
from db.database import create_ticket, get_ticket_for_session, mark_ticket_viewed

router = APIRouter()

TICKET_PATTERN = re.compile(r"#([a-fA-F0-9]{12})")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)


def _extract_user(request: Request):
    """Try to get user info from Bearer token. Returns None if not authenticated."""
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return None
    token = auth_header[7:]
    try:
        payload = decode_token(token)
        return {
            "user_id": payload.get("user_id"),
            "username": payload.get("sub"),
            "role": payload.get("role", "employee"),
        }
    except JWTError:
        return None


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest, req: Request):
    """Main chat endpoint — runs the RAG pipeline and returns an answer. Conversations are not persisted; each session is in-memory only."""
    rate_limit_chat(req)

    user = _extract_user(req)
    session_id = request.session_id or str(uuid.uuid4())

    ticket_match = TICKET_PATTERN.search(request.question)
    if ticket_match:
        ticket_id = ticket_match.group(1)
        ticket = await get_ticket_for_session(ticket_id, session_id)
        if ticket:
            if ticket["status"] == "closed":
                answer = f"**Status for Ticket #{ticket_id} (Closed):**\n\n{ticket['hr_response']}"
                if not ticket.get("employee_viewed", 0):
                    await mark_ticket_viewed(ticket_id)
            else:
                answer = (
                    f"**Status for Ticket #{ticket_id} (Open):**\n\n"
                    "Your question is still pending review by HR. We will update it soon!"
                )

            return ChatResponse(
                answer=answer,
                sources=[],
                session_id=session_id,
                model_used="system",
                fallback_used=False,
            )

    try:
        is_super_admin = user.get("role") == "super_admin" if user else False
        result = await answer_question(
            question=request.question,
            history=request.history or [],
            category=request.category,
            department=request.department,
            is_super_admin=is_super_admin,
        )
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating answer: {str(e)}")

    answer = result["answer"]

    return ChatResponse(
        answer=answer,
        sources=result["sources"],
        session_id=session_id,
        model_used=result["model_used"],
        fallback_used=result["fallback_used"],
        ticket_token=result.get("ticket_token"),
    )


@router.post("/chat/submit-ticket")
async def submit_ticket(payload: SubmitTicketRequest, req: Request):
    """Create a ticket with the employee's name and team name collected from the UI."""
    user = _extract_user(req)
    user_id = user.get("user_id") if user else None
    await create_ticket(
        ticket_id=payload.ticket_token,
        session_id=payload.session_id,
        question=payload.question,
        employee_name=payload.employee_name,
        team_name=payload.team_name,
        user_id=user_id,
        group_id=payload.group_id,
    )
    return {"status": "ok", "ticket_id": payload.ticket_token}



@router.get("/ticket/{ticket_id}")
async def get_ticket_status(ticket_id: str, session_id: str = Query(...)):
    """Check ticket status — requires the owning browser session_id."""
    ticket = await get_ticket_for_session(ticket_id, session_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    if ticket["status"] == "closed" and not ticket.get("employee_viewed", 0):
        await mark_ticket_viewed(ticket_id)
        ticket["employee_viewed"] = 1

    return {
        "ticket_id": ticket["ticket_id"],
        "status": ticket["status"],
        "hr_response": ticket.get("hr_response"),
        "question": ticket.get("question", ""),
        "employee_viewed": ticket.get("employee_viewed", 0),
    }

