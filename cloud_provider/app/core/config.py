"""
SSM Platform - FastAPI Application Configuration
Phase 2: Async & Scalability

Author: Platform Engineering Team
Date: 2024
"""

import os
from typing import List, Optional
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings with environment variable support"""
    
    # Application
    APP_NAME: str = "OneClickOps"
    APP_VERSION: str = "2.0.0"
    DEBUG: bool = False
    ENVIRONMENT: str = "development"
    
    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8022
    WORKERS: int = 4
    
    # CORS
    ALLOWED_ORIGINS: List[str] = ["*"]
    
    # Authentication
    JWT_SECRET: str = "change-me-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 60
    AUTH_DISABLED: bool = False
    
    # Vault
    VAULT_ADDR: str = "http://localhost:8200"
    VAULT_TOKEN: Optional[str] = None
    VAULT_MOUNT_POINT: str = "ssm"
    VAULT_ENABLED: bool = True
    
    # AWS
    AWS_ACCESS_KEY_ID: Optional[str] = None
    AWS_SECRET_ACCESS_KEY: Optional[str] = None
    AWS_REGION: str = "us-east-1"
    
    # Database
    DB_ADMIN_USERNAME: str = "dbadmin"
    DB_ADMIN_PASSWORD: Optional[str] = None
    
    # Terraform State
    TF_STATE_BUCKET: str = "ssm-terraform-state"
    TF_STATE_REGION: str = "us-east-1"
    TF_LOCK_TABLE: str = "ssm-terraform-locks"
    
    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    
    # Celery
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/1"
    
    # Rate Limiting
    RATE_LIMIT_REQUESTS: int = 100
    RATE_LIMIT_WINDOW: int = 60  # seconds
    
    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"  # json or text
    
    # Database for tracking (SQLite for dev, PostgreSQL for prod)
    DATABASE_URL: str = "sqlite:///./ssm_platform.db"
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance"""
    return Settings()


settings = get_settings()
