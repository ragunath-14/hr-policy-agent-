from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
import os
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("hr_policy_chatbot")

load_dotenv()

from routers import chat, admin
from routers.auth import router as auth_router
from routers.groups import router as groups_router
from routers.dm import router as dm_router
from db.database import init_db
from services.vector_store import get_collection_count

app = FastAPI(
    title="HR Policy Chatbot API",
    description="Standalone RAG-based HR Policy Q&A system",
    version="2.0.0",
)

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception during request {request.method} {request.url.path}: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected internal server error occurred. Please try again later."}
    )

ALLOWED_ORIGINS = os.getenv(
    "ALLOWED_ORIGINS",
    "http://localhost:5173,http://localhost:3000"
).split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.middleware("http")
async def add_security_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    return response

app.include_router(chat.router, prefix="/api", tags=["Chat"])
app.include_router(admin.router, prefix="/api/admin", tags=["Admin"])
app.include_router(auth_router, prefix="/api/auth", tags=["Auth"])
app.include_router(groups_router, prefix="/api/groups", tags=["Groups"])
app.include_router(dm_router, prefix="/api/dm", tags=["Direct Messages"])


@app.on_event("startup")
async def startup():
    await init_db()
    print("HR Policy Chatbot API v2 started")
    print(f"   Vector store chunks: {get_collection_count()}")


@app.get("/api/health")
async def health():
    """Health check endpoint."""
    return {
        "status": "ok",
        "message": "HR Policy Chatbot API is running",
        "vector_chunks": get_collection_count(),
    }


@app.get("/")
async def root():
    return {"message": "HR Policy Chatbot API v2. Visit /docs for API documentation."}
