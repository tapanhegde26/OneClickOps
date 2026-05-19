"""
SSM Platform - Database Models
SQLAlchemy models for tracking infrastructure and tasks

Author: Platform Engineering Team
Date: 2024
"""

from datetime import datetime
from typing import Optional
from sqlalchemy import Column, String, Integer, DateTime, Boolean, Text, Enum as SQLEnum, JSON
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import enum

from app.core.config import settings

Base = declarative_base()


class InfrastructureStatus(enum.Enum):
    """Infrastructure status enum"""
    PENDING = "pending"
    PROVISIONING = "provisioning"
    ACTIVE = "active"
    UPDATING = "updating"
    DELETING = "deleting"
    DELETED = "deleted"
    ERROR = "error"


class TaskStatus(enum.Enum):
    """Task status enum"""
    PENDING = "pending"
    STARTED = "started"
    RUNNING = "running"
    SUCCESS = "success"
    FAILURE = "failure"
    REVOKED = "revoked"


class Infrastructure(Base):
    """Infrastructure tracking model"""
    __tablename__ = "infrastructures"
    
    id = Column(String(36), primary_key=True)
    customer_name = Column(String(32), nullable=False, index=True)
    environment_name = Column(String(32), nullable=False, index=True)
    cloud_provider = Column(String(10), nullable=False, default="aws")
    platform_version = Column(String(5), nullable=False)
    environment_size = Column(String(10), nullable=False)
    environment_type = Column(String(10), nullable=False, default="dev")
    
    status = Column(SQLEnum(InfrastructureStatus), default=InfrastructureStatus.PENDING)
    
    # Cluster details
    cluster_name = Column(String(100))
    cluster_endpoint = Column(String(500))
    load_balancer_dns = Column(String(500))
    database_endpoints = Column(JSON, default=list)
    node_count = Column(Integer, default=0)
    
    # Configuration
    multisite_enabled = Column(Boolean, default=False)
    number_of_sites = Column(Integer, default=1)
    manifest_branch = Column(String(100))
    config_repo = Column(String(500))
    config_branch = Column(String(100))
    dns_enabled = Column(Boolean, default=False)
    
    # Terraform
    terraform_workspace = Column(String(200))
    terraform_state_key = Column(String(300))
    
    # Lifecycle
    created_at = Column(DateTime, default=datetime.utcnow)
    created_by = Column(String(100), nullable=False)
    updated_at = Column(DateTime, onupdate=datetime.utcnow)
    deleted_at = Column(DateTime)
    ttl_expires_at = Column(DateTime)
    
    # Task tracking
    current_task_id = Column(String(50))
    last_error = Column(Text)


class Task(Base):
    """Task tracking model"""
    __tablename__ = "tasks"
    
    id = Column(String(50), primary_key=True)  # Celery task ID
    request_id = Column(String(36), index=True)
    infrastructure_id = Column(String(36), index=True)
    
    task_type = Column(String(50), nullable=False)  # create, delete, update
    status = Column(SQLEnum(TaskStatus), default=TaskStatus.PENDING)
    
    progress = Column(Integer, default=0)
    current_step = Column(String(100))
    steps_completed = Column(JSON, default=list)
    steps_total = Column(Integer, default=0)
    
    started_at = Column(DateTime)
    completed_at = Column(DateTime)
    
    result = Column(JSON)
    error_message = Column(Text)
    error_traceback = Column(Text)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    created_by = Column(String(100))


class AuditLog(Base):
    """Audit log for security events"""
    __tablename__ = "audit_logs"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    
    event_type = Column(String(50), nullable=False, index=True)
    user_id = Column(String(100), index=True)
    user_email = Column(String(200))
    
    resource_type = Column(String(50))
    resource_id = Column(String(100))
    
    action = Column(String(50))
    status = Column(String(20))  # success, failure
    
    request_id = Column(String(36))
    ip_address = Column(String(50))
    user_agent = Column(String(500))
    
    details = Column(JSON)


# Database setup
engine = create_engine(
    settings.DATABASE_URL,
    connect_args={"check_same_thread": False} if "sqlite" in settings.DATABASE_URL else {}
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db():
    """Initialize database tables"""
    Base.metadata.create_all(bind=engine)


def get_db():
    """Get database session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
