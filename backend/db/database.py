"""
Async SQLAlchemy database layer.
PostgreSQL for production; SQLite file path supported for local dev.
"""
import os
from typing import Optional
from datetime import datetime, timezone
from sqlalchemy import Column, String, Integer, Float, Text, ForeignKey
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import select, update, delete

# Messages are persisted in database


# ── Engine Setup ────────────────────────────────────────────────
_raw_url = os.getenv("DATABASE_URL", "../data/chatbot.db")

if _raw_url.startswith("postgresql://"):
    DATABASE_URL = _raw_url.replace("postgresql://", "postgresql+asyncpg://", 1)
elif _raw_url.startswith("postgresql+asyncpg://"):
    DATABASE_URL = _raw_url
elif _raw_url.startswith("sqlite+aiosqlite://"):
    DATABASE_URL = _raw_url
else:
    DATABASE_URL = f"sqlite+aiosqlite:///{_raw_url}"

_is_sqlite = DATABASE_URL.startswith("sqlite")

engine = create_async_engine(
    DATABASE_URL,
    echo=False,
    connect_args={"check_same_thread": False} if _is_sqlite else {},
)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)


# ── ORM Models ──────────────────────────────────────────────────
class Base(DeclarativeBase):
    pass


class Document(Base):
    __tablename__ = "documents"
    id = Column(String, primary_key=True)
    filename = Column(String)
    upload_date = Column(String)
    chunks_count = Column(Integer)
    file_size_kb = Column(Float)
    category = Column(String, default="General")
    department = Column(String, default="All")
    description = Column(Text, default="")
    group_id = Column(Integer, nullable=True)


class Ticket(Base):
    __tablename__ = "tickets"
    ticket_id = Column(String, primary_key=True)
    session_id = Column(String)
    user_id = Column(Integer, nullable=True)   # linked to hr_users.id when logged in
    question = Column(Text)
    status = Column(String, default="open")
    hr_response = Column(Text)
    answer_type = Column(String, default="text")  # 'yes' | 'no' | 'text'
    created_at = Column(String)
    employee_viewed = Column(Integer, default=0)
    employee_name = Column(String, default="")
    team_name = Column(String, default="")
    group_id = Column(Integer, nullable=True)


class HRUser(Base):
    __tablename__ = "hr_users"
    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String, unique=True, nullable=False)
    full_name = Column(String, default="")
    hashed_password = Column(String, nullable=False)
    role = Column(String, default="employee")   # super_admin | admin | employee
    team_name = Column(String, default="")
    created_at = Column(String)
    is_active = Column(Integer, default=1)       # 0 = pending approval, 1 = active


class IngestionJob(Base):
    __tablename__ = "ingestion_jobs"
    task_id = Column(String, primary_key=True)
    status = Column(String, default="queued")
    progress_pct = Column(Integer, default=0)
    message = Column(Text, default="")
    chunks_count = Column(Integer, default=0)
    error = Column(Text, nullable=True)
    created_at = Column(String)
    updated_at = Column(String)


class GroupChat(Base):
    """A group chat room created by any user."""
    __tablename__ = "group_chats"
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String, nullable=False)
    team_name = Column(String, nullable=False)
    created_by = Column(String, default="")   # username of creator
    creator_id = Column(Integer, nullable=True)  # user_id of creator
    created_at = Column(String)



class GroupInvitation(Base):
    """An invitation to join a group chat."""
    __tablename__ = "group_invitations"
    id = Column(Integer, primary_key=True, autoincrement=True)
    group_id = Column(Integer, ForeignKey("group_chats.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("hr_users.id"), nullable=False)
    status = Column(String, default="pending")  # pending, accepted, declined
    invited_by = Column(String, default="")
    created_at = Column(String)


class GroupMember(Base):
    """A member of a group chat."""
    __tablename__ = "group_members"
    id = Column(Integer, primary_key=True, autoincrement=True)
    group_id = Column(Integer, ForeignKey("group_chats.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("hr_users.id"), nullable=False)
    joined_at = Column(String)


class DirectConversation(Base):
    """A private 1-on-1 DM thread between two users."""
    __tablename__ = "direct_conversations"
    id = Column(Integer, primary_key=True, autoincrement=True)
    user1_id = Column(Integer, ForeignKey("hr_users.id"), nullable=False)
    user2_id = Column(Integer, ForeignKey("hr_users.id"), nullable=False)
    created_at = Column(String)
    updated_at = Column(String)


class DirectMessage(Base):
    """A message in a private DM conversation."""
    __tablename__ = "direct_messages"
    id = Column(Integer, primary_key=True, autoincrement=True)
    conversation_id = Column(Integer, ForeignKey("direct_conversations.id"), nullable=False)
    sender_id = Column(Integer, ForeignKey("hr_users.id"), nullable=False)
    sender_username = Column(String, default="")
    sender_full_name = Column(String, default="")
    content = Column(Text, nullable=False)
    created_at = Column(String)


# ── Initialise DB ───────────────────────────────────────────────

_REQUIRED_COLUMNS: dict[str, list[tuple[str, str]]] = {
    "tickets": [
        ("user_id",         "INTEGER"),
        ("answer_type",     "TEXT DEFAULT 'text'"),
        ("employee_viewed", "INTEGER DEFAULT 0"),
        ("employee_name",   "TEXT DEFAULT ''"),
        ("team_name",       "TEXT DEFAULT ''"),
        ("hr_response",     "TEXT"),
        ("status",          "TEXT DEFAULT 'open'"),
        ("created_at",      "TEXT"),
        ("group_id",        "INTEGER"),
    ],
    "hr_users": [
        ("full_name",  "TEXT DEFAULT ''"),
        ("team_name",  "TEXT DEFAULT ''"),
        ("is_active",  "INTEGER DEFAULT 1"),
    ],
    "ingestion_jobs": [
        ("progress_pct",  "INTEGER DEFAULT 0"),
        ("message",       "TEXT DEFAULT ''"),
        ("chunks_count",  "INTEGER DEFAULT 0"),
        ("error",         "TEXT"),
        ("updated_at",    "TEXT"),
    ],
    "documents": [
        ("description", "TEXT DEFAULT ''"),
        ("group_id", "INTEGER"),
    ],
    "group_chats": [
        ("creator_id", "INTEGER"),
    ],
}


def _migrate_sync(conn):
    """Run inside run_sync — adds missing columns to avoid 'no such column' errors."""
    import sqlite3
    raw: sqlite3.Connection = conn.connection.dbapi_connection
    cursor = raw.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    existing_tables = {row[0] for row in cursor.fetchall()}

    for table, columns in _REQUIRED_COLUMNS.items():
        if table not in existing_tables:
            continue
        cursor.execute(f"PRAGMA table_info({table})")
        existing_cols = {row[1] for row in cursor.fetchall()}
        for col_name, col_def in columns:
            if col_name not in existing_cols:
                raw.execute(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_def}")
                print(f"[DB] Migrated: added {table}.{col_name}")
    raw.commit()


async def init_db():
    """Create all tables, auto-migrate missing columns, and seed default users."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        # Auto-migrate: add any new columns that don't exist yet
        if _is_sqlite:
            await conn.run_sync(_migrate_sync)

    async with AsyncSessionLocal() as session:
        result = await session.execute(select(HRUser).limit(1))
        if not result.scalars().first():
            from services.auth_service import hash_password
            now = datetime.now(timezone.utc).isoformat()

            superadmin = HRUser(
                username="superadmin",
                full_name="Super Administrator",
                hashed_password=hash_password("superadmin123"),
                role="super_admin",
                team_name="IT",
                created_at=now,
                is_active=1,
            )
            admin = HRUser(
                username="admin",
                full_name="HR Administrator",
                hashed_password=hash_password("admin123"),
                role="admin",
                team_name="HR",
                created_at=now,
                is_active=1,
            )
            session.add_all([superadmin, admin])
            await session.commit()
            print("[DB] Default users created:")
            print("     superadmin / superadmin123  (role: super_admin)")
            print("     admin      / admin123        (role: admin)")



# ── Documents ────────────────────────────────────────────────────
async def save_document(doc_id: str, filename: str, chunks_count: int,
                         file_size_kb: float, category: str = "General",
                         department: str = "All", description: str = "",
                         group_id: int = None):
    now = datetime.now(timezone.utc).isoformat()
    async with AsyncSessionLocal() as session:
        existing = await session.get(Document, doc_id)
        if existing:
            existing.filename = filename
            existing.chunks_count = chunks_count
            existing.file_size_kb = file_size_kb
            existing.category = category
            existing.department = department
            existing.description = description
            existing.group_id = group_id
        else:
            session.add(Document(
                id=doc_id,
                filename=filename,
                upload_date=now,
                chunks_count=chunks_count,
                file_size_kb=file_size_kb,
                category=category,
                department=department,
                description=description,
                group_id=group_id,
            ))
        await session.commit()


async def get_documents():
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(Document, GroupChat.name.label("group_name"))
            .outerjoin(GroupChat, Document.group_id == GroupChat.id)
            .where((Document.group_id == None) | (Document.group_id == 0))
            .order_by(Document.upload_date.desc())
        )
        rows = result.all()
    return [
        {
            "id": d.id,
            "filename": d.filename,
            "upload_date": d.upload_date,
            "chunks_count": d.chunks_count,
            "file_size_kb": d.file_size_kb,
            "category": d.category,
            "department": d.department,
            "description": d.description or "",
            "group_id": d.group_id,
            "group_name": group_name,
        }
        for d, group_name in rows
    ]


async def get_document_group_mapping() -> dict:
    """Return a mapping of doc_id -> group_id (or None)."""
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(Document.id, Document.group_id))
        rows = result.all()
    return {row[0]: row[1] for row in rows}


async def get_documents_for_group(group_id: int):
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(Document).where(Document.group_id == group_id).order_by(Document.upload_date.desc())
        )
        docs = result.scalars().all()
    return [
        {
            "id": d.id,
            "filename": d.filename,
            "upload_date": d.upload_date,
            "chunks_count": d.chunks_count,
            "file_size_kb": d.file_size_kb,
            "category": d.category,
            "department": d.department,
            "description": d.description or "",
            "group_id": d.group_id,
        }
        for d in docs
    ]


async def get_document_by_filename(filename: str):
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(Document).where(Document.filename == filename)
        )
        d = result.scalars().first()
    if d:
        return {
            "id": d.id,
            "filename": d.filename,
            "upload_date": d.upload_date,
            "chunks_count": d.chunks_count,
            "file_size_kb": d.file_size_kb,
            "category": d.category,
            "department": d.department,
        }
    return None


async def delete_document(doc_id: str):
    async with AsyncSessionLocal() as session:
        await session.execute(delete(Document).where(Document.id == doc_id))
        await session.commit()


# ── Ingestion Jobs ───────────────────────────────────────────────
async def create_ingestion_job(task_id: str):
    now = datetime.now(timezone.utc).isoformat()
    async with AsyncSessionLocal() as session:
        session.add(IngestionJob(
            task_id=task_id,
            status="queued",
            progress_pct=0,
            message="Job queued — waiting to start…",
            chunks_count=0,
            error=None,
            created_at=now,
            updated_at=now,
        ))
        await session.commit()


async def update_ingestion_job(task_id: str, status: str, progress_pct: int,
                               message: str, chunks_count: int = 0,
                               error: str = None):
    now = datetime.now(timezone.utc).isoformat()
    async with AsyncSessionLocal() as session:
        values = {
            "status": status,
            "progress_pct": progress_pct,
            "message": message,
            "chunks_count": chunks_count,
            "updated_at": now,
        }
        if error is not None:
            values["error"] = error
        await session.execute(
            update(IngestionJob).where(IngestionJob.task_id == task_id).values(**values)
        )
        await session.commit()


async def get_ingestion_job(task_id: str):
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(IngestionJob).where(IngestionJob.task_id == task_id)
        )
        job = result.scalars().first()
    if not job:
        return None
    return {
        "status": job.status,
        "progress_pct": job.progress_pct,
        "message": job.message,
        "chunks_count": job.chunks_count,
        "error": job.error,
    }


# ── Tickets ──────────────────────────────────────────────────────
async def create_ticket(
    ticket_id: str,
    session_id: str,
    question: str,
    employee_name: str = "",
    team_name: str = "",
    user_id: int = None,
    group_id: int = None,
):
    now = datetime.now(timezone.utc).isoformat()
    async with AsyncSessionLocal() as session:
        session.add(Ticket(
            ticket_id=ticket_id,
            session_id=session_id,
            user_id=user_id,
            question=question,
            status="open",
            created_at=now,
            employee_viewed=0,
            employee_name=employee_name,
            team_name=team_name,
            group_id=group_id,
        ))
        await session.commit()


def _ticket_to_dict(t):
    return {
        "ticket_id": t.ticket_id,
        "session_id": t.session_id,
        "user_id": t.user_id,
        "question": t.question,
        "status": t.status,
        "hr_response": t.hr_response,
        "answer_type": t.answer_type or "text",
        "created_at": t.created_at,
        "employee_viewed": t.employee_viewed,
        "employee_name": t.employee_name or "",
        "team_name": t.team_name or "",
        "group_id": t.group_id,
    }


async def get_all_tickets():
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(
                Ticket,
                GroupChat.name.label("group_name"),
                GroupChat.created_by.label("group_created_by"),
                GroupChat.creator_id.label("group_creator_id")
            )
            .outerjoin(GroupChat, Ticket.group_id == GroupChat.id)
            .order_by(Ticket.created_at.desc())
        )
        rows = result.all()
    
    results = []
    for ticket, group_name, group_created_by, group_creator_id in rows:
        d = _ticket_to_dict(ticket)
        d["group_name"] = group_name
        d["group_created_by"] = group_created_by
        d["group_creator_id"] = group_creator_id
        results.append(d)
    return results


async def get_tickets_for_user(user_id: int):
    """Return all tickets belonging to a specific user (by user_id)."""
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(
                Ticket,
                GroupChat.name.label("group_name"),
                GroupChat.created_by.label("group_created_by"),
                GroupChat.creator_id.label("group_creator_id")
            )
            .outerjoin(GroupChat, Ticket.group_id == GroupChat.id)
            .where(Ticket.user_id == user_id)
            .order_by(Ticket.created_at.desc())
        )
        rows = result.all()
    
    results = []
    for ticket, group_name, group_created_by, group_creator_id in rows:
        d = _ticket_to_dict(ticket)
        d["group_name"] = group_name
        d["group_created_by"] = group_created_by
        d["group_creator_id"] = group_creator_id
        results.append(d)
    return results


async def answer_ticket(ticket_id: str, hr_response: str, answer_type: str = "text"):
    async with AsyncSessionLocal() as session:
        await session.execute(
            update(Ticket)
            .where(Ticket.ticket_id == ticket_id)
            .values(status="closed", hr_response=hr_response, answer_type=answer_type)
        )
        await session.commit()


async def get_ticket_by_id(ticket_id: str):
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(
                Ticket,
                GroupChat.name.label("group_name"),
                GroupChat.created_by.label("group_created_by"),
                GroupChat.creator_id.label("group_creator_id")
            )
            .outerjoin(GroupChat, Ticket.group_id == GroupChat.id)
            .where(Ticket.ticket_id == ticket_id)
        )
        row = result.first()
    if row:
        ticket, group_name, group_created_by, group_creator_id = row
        d = _ticket_to_dict(ticket)
        d["group_name"] = group_name
        d["group_created_by"] = group_created_by
        d["group_creator_id"] = group_creator_id
        return d
    return None


async def get_ticket_for_session(ticket_id: str, session_id: str):
    ticket = await get_ticket_by_id(ticket_id)
    if ticket and ticket["session_id"] == session_id:
        return ticket
    return None


async def mark_ticket_viewed(ticket_id: str):
    async with AsyncSessionLocal() as session:
        await session.execute(
            update(Ticket).where(Ticket.ticket_id == ticket_id).values(employee_viewed=1)
        )
        await session.commit()


async def delete_ticket(ticket_id: str):
    async with AsyncSessionLocal() as session:
        await session.execute(delete(Ticket).where(Ticket.ticket_id == ticket_id))
        await session.commit()


# ── HR Users ─────────────────────────────────────────────────────
async def get_user_by_username(username: str):
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(HRUser).where(HRUser.username == username)
        )
        u = result.scalars().first()
    if u:
        return {
            "id": u.id,
            "username": u.username,
            "full_name": u.full_name or "",
            "hashed_password": u.hashed_password,
            "role": u.role,
            "team_name": u.team_name or "",
            "created_at": u.created_at,
            "is_active": u.is_active,
        }
    return None


async def get_user_by_id(user_id: int):
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(HRUser).where(HRUser.id == user_id)
        )
        u = result.scalars().first()
    if u:
        return {
            "id": u.id,
            "username": u.username,
            "full_name": u.full_name or "",
            "hashed_password": u.hashed_password,
            "role": u.role,
            "team_name": u.team_name or "",
            "created_at": u.created_at,
            "is_active": u.is_active,
        }
    return None


async def create_admin_user(
    username: str,
    hashed_password: str,
    role: str = "employee",
    full_name: str = "",
    team_name: str = "",
    is_active: int = 1,
):
    now = datetime.now(timezone.utc).isoformat()
    async with AsyncSessionLocal() as session:
        session.add(HRUser(
            username=username,
            full_name=full_name,
            hashed_password=hashed_password,
            role=role,
            team_name=team_name,
            created_at=now,
            is_active=is_active,
        ))
        await session.commit()


async def activate_user(user_id: int):
    """Super admin activates a pending user account."""
    async with AsyncSessionLocal() as session:
        await session.execute(
            update(HRUser).where(HRUser.id == user_id).values(is_active=1)
        )
        await session.commit()


async def reject_user(user_id: int):
    """Super admin rejects (hard-deletes) a pending user account."""
    async with AsyncSessionLocal() as session:
        await session.execute(delete(HRUser).where(HRUser.id == user_id))
        await session.commit()


async def delete_user(user_id: int):
    async with AsyncSessionLocal() as session:
        await session.execute(delete(HRUser).where(HRUser.id == user_id))
        await session.commit()


async def update_user(user_id: int, role: str = None, full_name: str = None, team_name: str = None, hashed_password: str = None):
    """Super admin updates a user's role, full name, team, and/or password."""
    values = {}
    if role is not None:
        values["role"] = role
    if full_name is not None:
        values["full_name"] = full_name
    if team_name is not None:
        values["team_name"] = team_name
    if hashed_password is not None:
        values["hashed_password"] = hashed_password
    if not values:
        return
    async with AsyncSessionLocal() as session:
        await session.execute(
            update(HRUser).where(HRUser.id == user_id).values(**values)
        )
        await session.commit()



async def get_all_users():
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(HRUser).order_by(HRUser.created_at))
        users = result.scalars().all()
    return [
        {
            "id": u.id,
            "username": u.username,
            "full_name": u.full_name or "",
            "role": u.role,
            "team_name": u.team_name or "",
            "created_at": u.created_at,
            "is_active": u.is_active,
        }
        for u in users
    ]


# ── Group Chats ──────────────────────────────────────────────────

async def create_group(name: str, team_name: str, created_by: str) -> int:
    now = datetime.now(timezone.utc).isoformat()
    async with AsyncSessionLocal() as db:
        group = GroupChat(
            name=name,
            team_name=team_name,
            created_by=created_by,
            created_at=now,
        )
        db.add(group)
        await db.commit()
        await db.refresh(group)
        return group.id


async def get_all_groups():
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(GroupChat).order_by(GroupChat.created_at.desc())
        )
        groups = result.scalars().all()
    return [
        {
            "id": g.id,
            "name": g.name,
            "team_name": g.team_name,
            "created_by": g.created_by,
            "created_at": g.created_at,
        }
        for g in groups
    ]


async def get_groups_for_team(team_name: str):
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(GroupChat)
            .where(GroupChat.team_name == team_name)
            .order_by(GroupChat.created_at.desc())
        )
        groups = result.scalars().all()
    return [
        {
            "id": g.id,
            "name": g.name,
            "team_name": g.team_name,
            "created_by": g.created_by,
            "created_at": g.created_at,
        }
        for g in groups
    ]


async def delete_group(group_id: int):
    _group_messages.pop(group_id, None)
    async with AsyncSessionLocal() as db:
        await db.execute(delete(GroupInvitation).where(GroupInvitation.group_id == group_id))
        await db.execute(delete(GroupMember).where(GroupMember.group_id == group_id))
        await db.execute(delete(GroupChat).where(GroupChat.id == group_id))
        await db.commit()


# Group chat messages are intentionally not persisted to the database — they
# live only in this process's memory so a server restart (or a client
# refresh, which re-scopes its view to "now") leaves no chat history behind.
_group_messages: dict[int, list[dict]] = {}
_group_message_id_seq = 0


async def save_group_message(group_id: int, user_id: Optional[int], username: str, full_name: str, content: str):
    global _group_message_id_seq
    _group_message_id_seq += 1
    now = datetime.now(timezone.utc).isoformat()
    _group_messages.setdefault(group_id, []).append({
        "id": _group_message_id_seq,
        "group_id": group_id,
        "user_id": user_id,
        "username": username,
        "full_name": full_name,
        "content": content,
        "created_at": now,
    })


async def get_messages_for_group(group_id: int, user_id: Optional[int] = None):
    messages = _group_messages.get(group_id, [])
    if user_id is not None:
        messages = [m for m in messages if m["user_id"] == user_id]

    async with AsyncSessionLocal() as db:
        u_result = await db.execute(select(HRUser.id, HRUser.role))
        user_roles = dict(u_result.all())

    return [
        {
            **m,
            "role": user_roles.get(m["user_id"], "employee") if m["username"] != "HR Assistant" else "assistant",
        }
        for m in messages
    ]


# ── Group Invitations ────────────────────────────────────────────

async def create_invitation(group_id: int, user_id: int, invited_by: str) -> int:
    """Create a pending invitation for a user to join a group."""
    now = datetime.now(timezone.utc).isoformat()
    async with AsyncSessionLocal() as db:
        # Check if invitation already exists
        existing = await db.execute(
            select(GroupInvitation)
            .where(GroupInvitation.group_id == group_id)
            .where(GroupInvitation.user_id == user_id)
            .where(GroupInvitation.status == "pending")
        )
        if existing.scalars().first():
            return -1  # already invited
        inv = GroupInvitation(
            group_id=group_id,
            user_id=user_id,
            invited_by=invited_by,
            status="pending",
            created_at=now,
        )
        db.add(inv)
        await db.commit()
        await db.refresh(inv)
        return inv.id


async def get_pending_invitations_for_user(user_id: int):
    """Return pending invitations for a user, joined with group info."""
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(GroupInvitation, GroupChat)
            .join(GroupChat, GroupInvitation.group_id == GroupChat.id)
            .where(GroupInvitation.user_id == user_id)
            .where(GroupInvitation.status == "pending")
            .order_by(GroupInvitation.created_at.desc())
        )
        rows = result.all()
    return [
        {
            "id": inv.id,
            "group_id": inv.group_id,
            "group_name": grp.name,
            "team_name": grp.team_name,
            "invited_by": inv.invited_by,
            "created_at": inv.created_at,
        }
        for inv, grp in rows
    ]


async def accept_invitation(inv_id: int, user_id: int) -> bool:
    """Accept an invitation — mark it accepted and add the user as a group member."""
    now = datetime.now(timezone.utc).isoformat()
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(GroupInvitation)
            .where(GroupInvitation.id == inv_id)
            .where(GroupInvitation.user_id == user_id)
        )
        inv = result.scalars().first()
        if not inv or inv.status != "pending":
            return False
        inv.status = "accepted"
        # Add to group_members if not already there
        mem_check = await db.execute(
            select(GroupMember)
            .where(GroupMember.group_id == inv.group_id)
            .where(GroupMember.user_id == user_id)
        )
        if not mem_check.scalars().first():
            db.add(GroupMember(group_id=inv.group_id, user_id=user_id, joined_at=now))
        await db.commit()
    return True


async def decline_invitation(inv_id: int, user_id: int) -> bool:
    """Decline an invitation."""
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(GroupInvitation)
            .where(GroupInvitation.id == inv_id)
            .where(GroupInvitation.user_id == user_id)
        )
        inv = result.scalars().first()
        if not inv or inv.status != "pending":
            return False
        inv.status = "declined"
        await db.commit()
    return True


async def is_group_member(group_id: int, user_id: int) -> bool:
    """Check if a user is an accepted member of a group."""
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(GroupMember)
            .where(GroupMember.group_id == group_id)
            .where(GroupMember.user_id == user_id)
        )
        return result.scalars().first() is not None


async def get_group_members(group_id: int):
    """Return list of group members with user info."""
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(GroupMember, HRUser)
            .join(HRUser, GroupMember.user_id == HRUser.id)
            .where(GroupMember.group_id == group_id)
            .order_by(GroupMember.joined_at.asc())
        )
        rows = result.all()
    return [
        {
            "user_id": u.id,
            "username": u.username,
            "full_name": u.full_name or "",
            "role": u.role,
            "team_name": u.team_name or "",
            "joined_at": m.joined_at,
        }
        for m, u in rows
    ]


async def add_group_member(group_id: int, user_id: int):
    """Add user directly to a group (used when creator creates the group)."""
    now = datetime.now(timezone.utc).isoformat()
    async with AsyncSessionLocal() as db:
        # Check if already a member
        existing = await db.execute(
            select(GroupMember)
            .where(GroupMember.group_id == group_id)
            .where(GroupMember.user_id == user_id)
        )
        if existing.scalars().first():
            return
        db.add(GroupMember(group_id=group_id, user_id=user_id, joined_at=now))
        await db.commit()


async def remove_group_member(group_id: int, user_id: int) -> bool:
    """Remove a user from a group by deleting their membership record and updating invitation."""
    async with AsyncSessionLocal() as db:
        # Check if they are a member
        res = await db.execute(
            select(GroupMember)
            .where(GroupMember.group_id == group_id)
            .where(GroupMember.user_id == user_id)
        )
        member = res.scalars().first()
        if not member:
            return False
            
        await db.execute(
            delete(GroupMember)
            .where(GroupMember.group_id == group_id)
            .where(GroupMember.user_id == user_id)
        )
        
        # Also clean up invitations so they are not pending or active
        await db.execute(
            delete(GroupInvitation)
            .where(GroupInvitation.group_id == group_id)
            .where(GroupInvitation.user_id == user_id)
        )
        
        await db.commit()
    return True



async def get_groups_for_user(user_id: int, username: str = None):
    """Return all groups a user is a member of or created."""
    async with AsyncSessionLocal() as db:
        stmt = select(GroupChat).outerjoin(GroupMember, GroupMember.group_id == GroupChat.id)
        cond = GroupMember.user_id == user_id
        if username:
            cond = cond | (GroupChat.creator_id == user_id) | (GroupChat.created_by == username)
        else:
            cond = cond | (GroupChat.creator_id == user_id)
        result = await db.execute(
            stmt.where(cond).distinct().order_by(GroupChat.created_at.desc())
        )
        groups = result.scalars().all()
    return [
        {
            "id": g.id,
            "name": g.name,
            "team_name": g.team_name,
            "created_by": g.created_by,
            "creator_id": g.creator_id,
            "created_at": g.created_at,
        }
        for g in groups
    ]


async def create_group_with_creator(name: str, team_name: str, created_by: str, creator_id: int) -> int:
    """Create a group and auto-add the creator as the first member."""
    now = datetime.now(timezone.utc).isoformat()
    async with AsyncSessionLocal() as db:
        group = GroupChat(
            name=name,
            team_name=team_name,
            created_by=created_by,
            creator_id=creator_id,
            created_at=now,
        )
        db.add(group)
        await db.commit()
        await db.refresh(group)
        # Auto-add creator as a member
        db.add(GroupMember(group_id=group.id, user_id=creator_id, joined_at=now))
        await db.commit()
        return group.id


async def get_group_by_id(group_id: int):
    """Return a single group by id."""
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(GroupChat).where(GroupChat.id == group_id)
        )
        g = result.scalars().first()
    if not g:
        return None
    return {
        "id": g.id,
        "name": g.name,
        "team_name": g.team_name,
        "created_by": g.created_by,
        "creator_id": g.creator_id,
        "created_at": g.created_at,
    }


# ── Direct Messages (DMs) ─────────────────────────────────────────

async def get_or_create_dm_thread(user1_id: int, user2_id: int) -> int:
    """Get or create a DM conversation between two users. Returns conversation id."""
    now = datetime.now(timezone.utc).isoformat()
    lo, hi = min(user1_id, user2_id), max(user1_id, user2_id)
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(DirectConversation)
            .where(
                ((DirectConversation.user1_id == lo) & (DirectConversation.user2_id == hi))
            )
        )
        conv = result.scalars().first()
        if conv:
            return conv.id
        conv = DirectConversation(user1_id=lo, user2_id=hi, created_at=now, updated_at=now)
        db.add(conv)
        await db.commit()
        await db.refresh(conv)
        return conv.id


async def send_direct_message(conv_id: int, sender_id: int, sender_username: str,
                              sender_full_name: str, content: str):
    """Save a DM message and update the conversation's updated_at."""
    now = datetime.now(timezone.utc).isoformat()
    async with AsyncSessionLocal() as db:
        msg = DirectMessage(
            conversation_id=conv_id,
            sender_id=sender_id,
            sender_username=sender_username,
            sender_full_name=sender_full_name,
            content=content,
            created_at=now,
        )
        db.add(msg)
        await db.execute(
            update(DirectConversation)
            .where(DirectConversation.id == conv_id)
            .values(updated_at=now)
        )
        await db.commit()


async def get_dm_messages(conv_id: int):
    """Return messages for a DM conversation."""
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(DirectMessage)
            .where(DirectMessage.conversation_id == conv_id)
            .order_by(DirectMessage.id.asc())
        )
        messages = result.scalars().all()
    return [
        {
            "id": m.id,
            "conversation_id": m.conversation_id,
            "sender_id": m.sender_id,
            "sender_username": m.sender_username,
            "sender_full_name": m.sender_full_name,
            "content": m.content,
            "created_at": m.created_at,
        }
        for m in messages
    ]


async def list_dm_threads_for_user(user_id: int):
    """List all DM threads for a user with the other participant's info."""
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(DirectConversation)
            .where(
                (DirectConversation.user1_id == user_id) |
                (DirectConversation.user2_id == user_id)
            )
            .order_by(DirectConversation.updated_at.desc())
        )
        convs = result.scalars().all()

        threads = []
        for conv in convs:
            other_id = conv.user2_id if conv.user1_id == user_id else conv.user1_id
            u_result = await db.execute(select(HRUser).where(HRUser.id == other_id))
            other = u_result.scalars().first()
            # Get last message
            msg_result = await db.execute(
                select(DirectMessage)
                .where(DirectMessage.conversation_id == conv.id)
                .order_by(DirectMessage.id.desc())
                .limit(1)
            )
            last_msg = msg_result.scalars().first()
            threads.append({
                "id": conv.id,
                "other_user_id": other_id,
                "other_username": other.username if other else "",
                "other_full_name": other.full_name if other else "",
                "other_role": other.role if other else "",
                "last_message": last_msg.content if last_msg else "",
                "last_message_at": last_msg.created_at if last_msg else conv.created_at,
                "updated_at": conv.updated_at,
            })
        return threads


async def is_dm_participant(conv_id: int, user_id: int) -> bool:
    """Check if a user is a participant in a DM conversation."""
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(DirectConversation)
            .where(DirectConversation.id == conv_id)
            .where(
                (DirectConversation.user1_id == user_id) |
                (DirectConversation.user2_id == user_id)
            )
        )
        return result.scalars().first() is not None
