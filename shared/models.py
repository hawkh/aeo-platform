"""SQLAlchemy models for AEO Platform."""

import uuid
from datetime import datetime
from enum import Enum

from sqlalchemy import String, Text, DateTime, ForeignKey, Index, Float, Integer
from sqlalchemy.dml import Insert
from sqlalchemy.orm import Mapped, mapped_column, relationship

from shared.database import Base


class JobStatus(str, Enum):
    """Job status enumeration."""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class DiagnosticJob(Base):
    """Diagnostic job model."""
    
    __tablename__ = "diagnostic_jobs"
    
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    query: Mapped[str] = mapped_column(Text, nullable=False)
    brand: Mapped[str] = mapped_column(String(200), nullable=False)
    models: Mapped[list[str]] = mapped_column(type_=list[str], nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default=JobStatus.PENDING)
    result: Mapped[dict | None] = mapped_column(default=None)
    error: Mapped[str | None] = mapped_column(Text, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    
    # Relationships
    llm_responses: Mapped[list["LLMResponse"]] = relationship(back_populates="job")
    
    __table_args__ = (
        Index("idx_diagnostic_jobs_status", "status"),
        Index("idx_diagnostic_jobs_created_at", "created_at"),
    )


class LLMResponse(Base):
    """LLM response model for storing individual model outputs."""
    
    __tablename__ = "llm_responses"
    
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    job_id: Mapped[str] = mapped_column(String(36), ForeignKey("diagnostic_jobs.id"), nullable=False)
    model: Mapped[str] = mapped_column(String(100), nullable=False)
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    response: Mapped[str] = mapped_column(Text, nullable=False)
    tokens_used: Mapped[int] = mapped_column(Integer, default=0)
    cost_cents: Mapped[int] = mapped_column(Integer, default=0)
    latency_ms: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    # Relationships
    job: Mapped["DiagnosticJob"] = relationship(back_populates="llm_responses")
    
    __table_args__ = (
        Index("idx_llm_responses_job_id", "job_id"),
        Index("idx_llm_responses_model", "model"),
    )
