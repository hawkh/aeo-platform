"""Health check endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text

from shared.database import get_db
from shared.config import Settings

router = APIRouter()
settings = Settings()


@router.get("/")
async def health_check(db: AsyncSession = Depends(get_db)):
    """Basic health check."""
    try:
        # Check database connectivity
        await db.execute(text("SELECT 1"))
        db_status = "healthy"
    except Exception:
        db_status = "unhealthy"
    
    return {
        "status": "ok" if db_status == "healthy" else "degraded",
        "service": "aeo-platform",
        "database": db_status,
        "version": "1.0.0",
    }


@router.get("/ready")
async def readiness_check(db: AsyncSession = Depends(get_db)):
    """Readiness check for load balancer."""
    try:
        await db.execute(text("SELECT 1"))
        return {"status": "ready"}
    except Exception:
        from fastapi.responses import JSONResponse
        return JSONResponse(
            status_code=503,
            content={"status": "not ready", "database": "unavailable"},
        )


@router.get("/live")
async def liveness_check():
    """Liveness check — no external dependencies."""
    return {"status": "alive"}
