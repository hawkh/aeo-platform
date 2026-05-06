"""AEO Platform API — Production-ready FastAPI application."""

import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Depends, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from prometheus_client import make_asgi_app
from structlog import get_logger

# Add shared module to path using PYTHONPATH-compatible approach
shared_path = str(Path(__file__).parent.parent.parent / "shared")
if shared_path not in sys.path:
    sys.path.insert(0, shared_path)

from config import Settings
from logging_config import configure_logging
from routes import health, diagnostic, jobs

# Configure logging early
configure_logging()
logger = get_logger(__name__)

# Load settings
settings = Settings()

# Lifespan context manager
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application lifecycle."""
    logger.info("api.startup", environment=settings.environment)
    yield
    logger.info("api.shutdown")


# Create FastAPI app
app = FastAPI(
    title="AEO Platform API",
    description="Production-ready AEO diagnostic and measurement platform",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs" if settings.environment != "production" else None,
    redoc_url="/redoc" if settings.environment != "production" else None,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

# Rate limiting
limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Mount Prometheus metrics
app.mount("/metrics", make_asgi_app())

# Include routers
app.include_router(health.router, prefix="/health", tags=["health"])
app.include_router(diagnostic.router, prefix="/v1/diagnostic", tags=["diagnostic"])
app.include_router(jobs.router, prefix="/v1/jobs", tags=["jobs"])


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "service": "aeo-platform",
        "version": "1.0.0",
        "environment": settings.environment,
        "docs": "/docs" if settings.environment != "production" else "disabled",
    }


# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Log all unhandled exceptions."""
    logger.error(
        "api.unhandled_exception",
        path=request.url.path,
        method=request.method,
        error=str(exc),
        exc_info=True,
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"error": "Internal server error", "detail": str(exc) if settings.debug else None},
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        workers=4,
        log_config=None,  # Use structlog
    )
