"""Database-backed ingestion job tracker."""
from typing import Dict, Any, Optional
from db.database import create_ingestion_job, update_ingestion_job, get_ingestion_job


async def create_job(task_id: str):
    await create_ingestion_job(task_id)


async def update_job(task_id: str, status: str, progress_pct: int,
                     message: str, chunks_count: int = 0):
    await update_ingestion_job(
        task_id, status=status, progress_pct=progress_pct,
        message=message, chunks_count=chunks_count,
    )


async def fail_job(task_id: str, error: str):
    await update_ingestion_job(
        task_id, status="error", progress_pct=0,
        message="Ingestion failed", error=error,
    )


async def get_job(task_id: str) -> Optional[Dict[str, Any]]:
    return await get_ingestion_job(task_id)
