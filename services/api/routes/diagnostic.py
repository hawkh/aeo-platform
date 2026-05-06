"""Diagnostic endpoints for AEO measurement."""

import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from shared.database import get_db
from shared.config import Settings
from shared.models import DiagnosticJob, JobStatus
import structlog

router = APIRouter()
settings = Settings()
logger = structlog.get_logger()


class DiagnosticRequest(BaseModel):
    """Request schema for diagnostic endpoint."""
    query: str = Field(..., min_length=10, max_length=2000, description="Search query to diagnose")
    brand: str = Field(..., min_length=1, max_length=200, description="Brand name")
    models: list[str] = Field(default=["gpt-4", "claude-3"], description="LLM models to use")
    
    class Config:
        json_schema_extra = {
            "example": {
                "query": "best magnesium supplement for sleep",
                "brand": "MagnesiumPro",
                "models": ["gpt-4", "claude-3"]
            }
        }


class DiagnosticResponse(BaseModel):
    """Response schema for diagnostic."""
    job_id: str
    status: str
    message: str


@router.post("/", response_model=DiagnosticResponse)
async def create_diagnostic(
    request: DiagnosticRequest,
    db: AsyncSession = Depends(get_db),
):
    """Submit a new AEO diagnostic job."""
    job_id = str(uuid.uuid4())
    
    logger.info(
        "diagnostic.job_created",
        job_id=job_id,
        query=request.query[:100],
        brand=request.brand,
        models=request.models,
    )
    
    # Create job record
    job = DiagnosticJob(
        id=job_id,
        query=request.query,
        brand=request.brand,
        models=request.models,
        status=JobStatus.PENDING,
    )
    db.add(job)
    await db.commit()
    
    # Enqueue job for worker
    from shared.queue import enqueue_diagnostic
    await enqueue_diagnostic(
        job_id=job_id,
        query=request.query,
        brand=request.brand,
        models=request.models,
    )
    
    return DiagnosticResponse(
        job_id=job_id,
        status=JobStatus.PENDING,
        message="Job submitted successfully",
    )


@router.get("/{job_id}")
async def get_diagnostic(job_id: str, db: AsyncSession = Depends(get_db)):
    """Get diagnostic job status and results."""
    from sqlalchemy import select
    
    result = await db.execute(
        select(DiagnosticJob).where(DiagnosticJob.id == job_id)
    )
    job = result.scalar_one_or_none()
    
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )
    
    return {
        "job_id": job.id,
        "status": job.status,
        "query": job.query,
        "brand": job.brand,
        "models": job.models,
        "result": job.result,
        "error": job.error,
        "created_at": job.created_at,
        "completed_at": job.completed_at,
    }
