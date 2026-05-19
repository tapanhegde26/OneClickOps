"""
SSM Platform - Pydantic Response Models
Phase 2: Async & Scalability

Author: Platform Engineering Team
Date: 2024
"""

from typing import List, Optional, Dict, Any
from datetime import datetime
from enum import Enum
from pydantic import BaseModel, Field


class TaskStatus(str, Enum):
    """Task execution status"""
    PENDING = "pending"
    STARTED = "started"
    RUNNING = "running"
    SUCCESS = "success"
    FAILURE = "failure"
    REVOKED = "revoked"


class InfrastructureStatus(str, Enum):
    """Infrastructure status"""
    PROVISIONING = "provisioning"
    ACTIVE = "active"
    UPDATING = "updating"
    DELETING = "deleting"
    DELETED = "deleted"
    ERROR = "error"


class UserResponse(BaseModel):
    """User information response"""
    user_id: str
    email: str
    name: str
    roles: List[str]


class TokenResponse(BaseModel):
    """Authentication token response"""
    access_token: str
    refresh_token: Optional[str] = None
    token_type: str = "bearer"
    expires_in: int = Field(description="Token expiry in seconds")
    user: Optional[UserResponse] = None


class TaskResponse(BaseModel):
    """Async task response"""
    task_id: str = Field(description="Celery task ID")
    status: TaskStatus
    message: str
    created_at: datetime = Field(default_factory=datetime.utcnow)


class CreateInfrastructureResponse(BaseModel):
    """Response for infrastructure creation"""
    request_id: str = Field(description="Request tracking ID")
    task_id: str = Field(description="Background task ID")
    status: TaskStatus = TaskStatus.PENDING
    message: str = "Infrastructure creation task queued"
    estimated_minutes: int = Field(default=30, description="Estimated completion time")
    tracking_url: str = Field(description="URL to track progress")
    websocket_url: str = Field(description="WebSocket URL for real-time updates")
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "request_id": "550e8400-e29b-41d4-a716-446655440000",
                "task_id": "abc123-task-id",
                "status": "pending",
                "message": "Infrastructure creation task queued",
                "estimated_minutes": 30,
                "tracking_url": "/api/v1/tasks/abc123-task-id",
                "websocket_url": "/ws/tasks/abc123-task-id"
            }
        }
    }


class TaskProgressResponse(BaseModel):
    """Task progress details"""
    task_id: str
    status: TaskStatus
    progress: int = Field(ge=0, le=100, description="Progress percentage")
    current_step: str = Field(description="Current step name")
    steps_completed: List[str] = Field(default_factory=list)
    steps_remaining: List[str] = Field(default_factory=list)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None
    result: Optional[Dict[str, Any]] = None


class InfrastructureDetails(BaseModel):
    """Infrastructure details"""
    id: str
    customer_name: str
    environment_name: str
    cloud_provider: str
    platform_version: str
    environment_size: str
    status: InfrastructureStatus
    cluster_name: Optional[str] = None
    cluster_endpoint: Optional[str] = None
    load_balancer_dns: Optional[str] = None
    database_endpoints: List[str] = Field(default_factory=list)
    node_count: int = 0
    created_at: datetime
    created_by: str
    updated_at: Optional[datetime] = None
    ttl_expires_at: Optional[datetime] = None
    task_id: Optional[str] = None


class InfrastructureListResponse(BaseModel):
    """List of infrastructures"""
    total: int
    page: int = 1
    page_size: int = 20
    items: List[InfrastructureDetails]


class DeleteInfrastructureResponse(BaseModel):
    """Response for infrastructure deletion"""
    request_id: str
    task_id: str
    status: TaskStatus = TaskStatus.PENDING
    message: str = "Infrastructure deletion task queued"


class HealthResponse(BaseModel):
    """Health check response"""
    status: str
    version: str
    environment: str


class ReadinessResponse(BaseModel):
    """Readiness check response"""
    status: str
    components: Dict[str, str]


class ErrorDetail(BaseModel):
    """Error detail"""
    field: Optional[str] = None
    message: str
    code: Optional[str] = None


class ErrorResponse(BaseModel):
    """Standard error response"""
    error: str
    code: str
    request_id: Optional[str] = None
    details: Optional[List[ErrorDetail]] = None
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "error": "Validation failed",
                "code": "VALIDATION_ERROR",
                "request_id": "550e8400-e29b-41d4-a716-446655440000",
                "details": [
                    {"field": "customer_name", "message": "Field is required"}
                ]
            }
        }
    }
