from pydantic import BaseModel, Field
from typing import Optional, List


# ── Chat ────────────────────────────────────────────────────────

class ChatMessage(BaseModel):
    role: str  # "user" or "assistant"
    content: str


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    session_id: Optional[str] = None
    history: Optional[List[ChatMessage]] = Field(default_factory=list)
    category: Optional[str] = None
    department: Optional[str] = None


class SourceChunk(BaseModel):
    content: str
    source: str
    page: Optional[int] = None
    score: Optional[float] = None


class ChatResponse(BaseModel):
    answer: str
    sources: List[SourceChunk] = []
    session_id: str
    model_used: str
    fallback_used: bool = False
    ticket_token: Optional[str] = None
    is_ticket_only: bool = False


# ── Admin ───────────────────────────────────────────────────────

class UploadResponse(BaseModel):
    success: bool
    document_id: str
    filename: str
    chunks_count: int
    message: str


class DeleteResponse(BaseModel):
    success: bool
    message: str


class TicketAnswer(BaseModel):
    hr_response: str


class SubmitTicketRequest(BaseModel):
    ticket_token: str
    session_id: str
    question: str
    employee_name: str = ""
    team_name: str = ""
    group_id: Optional[int] = None


# ── Auth / Users ─────────────────────────────────────────────────

class SignupRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=6, max_length=100)
    full_name: str = Field(..., min_length=1, max_length=100)
    team_name: str = Field(..., min_length=1, max_length=100)
    role: str = Field("employee")   # employee | admin (super_admin not self-assignable)


class UserOut(BaseModel):
    id: int
    username: str
    full_name: str
    role: str
    team_name: str
    created_at: str
    is_active: int


class UserCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=6)
    full_name: str = Field(..., min_length=1, max_length=100)
    team_name: str = Field(default="")
    role: str = Field("employee")
    is_active: int = Field(1)


# ── Group Chat ────────────────────────────────────────────────────

class CreateGroupRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    team_name: str = Field(..., min_length=1, max_length=100)


class GroupOut(BaseModel):
    id: int
    name: str
    team_name: str
    created_by: str
    created_at: str


class GroupMessageOut(BaseModel):
    id: int
    group_id: int
    user_id: Optional[int]
    username: str
    full_name: str
    content: str
    created_at: str
    role: Optional[str] = "employee"


class SendGroupMessageRequest(BaseModel):
    content: str = Field(..., min_length=1, max_length=4000)
    is_bot_query: bool = False   # True = ask the chatbot; answer posted as group message


class InviteUsersRequest(BaseModel):
    user_ids: List[int] = Field(..., min_items=1)


class GroupMemberOut(BaseModel):
    user_id: int
    username: str
    full_name: str
    role: str
    team_name: str
    joined_at: str


class GroupInvitationOut(BaseModel):
    id: int
    group_id: int
    group_name: str
    team_name: str
    invited_by: str
    created_at: str


# ── Direct Messages ───────────────────────────────────────────────

class SendDMRequest(BaseModel):
    content: str = Field(..., min_length=1, max_length=4000)


class OpenDMRequest(BaseModel):
    target_user_id: int


class DMMessageOut(BaseModel):
    id: int
    conversation_id: int
    sender_id: int
    sender_username: str
    sender_full_name: str
    content: str
    created_at: str


class DMThreadOut(BaseModel):
    id: int
    other_user_id: int
    other_username: str
    other_full_name: str
    other_role: str
    last_message: str
    last_message_at: str
    updated_at: str
