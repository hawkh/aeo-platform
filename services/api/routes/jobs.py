"""Job management endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc

from shared.database import get_db
from shared.models import DiagnosticJob, JobStatus

router = APIRouter()


@router.get("/")
async def list_jobs(
    status: JobStatus | None = Query(None, description="Filter by status"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    """List diagnostic jobs."""
    from sqlalchemy import select
    
    query = select(DiagnosticJob).order_by(desc(DiagnosticJob.created_at))
    
    if status:
        query = query.where(DiagnosticJob.status == status)
    
    query = query.limit(limit).offset(offset)
    
    result = await db.execute(query)
    jobs = result.scalars().all()
    
    return {
        "total": len(jobs),
        "jobs": [
            {
                "job_id": j.id,
                "status": j.status,
                "query": j.query[:100],
                "brand": j.brand,
                "created_at": j.created_at,
            }
            for j in jobs
        ],
    }


@router.get("/{job_id}")
async def get_job(job_id: str, db: AsyncSession = Depends(get_db)):
    """Get job details."""
    from sqlalchemy import select
    
    result = await db.execute(
        select(DiagnosticJob).where(DiagnosticJob.id == job_id)
    )
    job = result.scalar_one_or_none()
    
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    return job
