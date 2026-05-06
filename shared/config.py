"""Shared configuration using Pydantic Settings."""

from typing import List
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings with environment variable support."""
    
    # Environment
    environment: str = "development"
    debug: bool = False
    
    # API
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    
    # Database
    database_url: str = "postgresql://aeo_admin:dev_password@localhost:5432/aeo"

    # Database pool settings (per-service, not per-worker)
    db_pool_size: int = 5  # Each worker gets 5 connections (not 20)
    db_max_overflow: int = 3
    db_pool_timeout: int = 30
    db_pool_recycle: int = 1800
    
    # Redis
    redis_url: str = "redis://localhost:6379/0"
    
    # CORS
    allowed_origins: List[str] = ["*"]
    
    # Auth
    jwt_secret: str = "dev-secret-change-in-prod"
    api_key_header: str = "X-API-Key"
    
    # Rate limiting
    rate_limit_per_minute: int = 100
    
    # LLM Providers
    openai_api_key: str = ""
    anthropic_api_key: str = ""
    
    # Observability
    sentry_dsn: str = ""
    log_level: str = "INFO"
    
    # Budget controls
    default_monthly_budget_cents: int = 10000  # $100
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


settings = Settings()
