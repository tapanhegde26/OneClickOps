"""
SSM Platform - Task Endpoints
Task tracking and management API

Author: Platform Engineering Team
Date: 2024
"""

from typing import Optional
from fastapi import APIRouter, HTTPException, status, Depends, Query
from celery.result import AsyncResult

from app.models.responses import TaskProgressResponse, TaskStatus, ErrorResponse
from app.services.auth import get_current_user, require_roles, Role
from app.tasks.celery_app import celery_app
from app.core.logging import get_logger

logger = get_logger(__name__)

router = APIRouter()


def _celery_state_to_status(state: str) -> TaskStatus:
    """Convert Celery state to TaskStatus"""
    mapping = {
        "PENDING": TaskStatus.PENDING,
        "STARTED": TaskStatus.STARTED,
        "PROGRESS": TaskStatus.RUNNING,
        "SUCCESS": TaskStatus.SUCCESS,
        "FAILURE": TaskStatus.FAILURE,
        "REVOKED": TaskStatus.REVOKED
    }
    return mapping.get(state, TaskStatus.PENDING)


@router.get(
    "/{task_id}",
    response_model=TaskProgressResponse,
    responses={
        404: {"model": ErrorResponse, "description": "Task not found"}
    },
    summary="Get Task Status",
    description="Get current status and progress of a task"
)
async def get_task_status(
    task_id: str,
    current_user: dict = Depends(get_current_user)
):
    """
    Get task status and progress.
    
    Returns detailed progress information including:
    - Current step being executed
    - Completed steps
    - Remaining steps
    - Progress percentage
    - Result (if completed)
    - Error message (if failed)
    """
    
    result = AsyncResult(task_id, app=celery_app)
    
    if result.state == "PENDING" and result.result is None:
        # Task might not exist or hasn't started
        # In production, check database for task record
        pass
    
    status = _celery_state_to_status(result.state)
    
    # Get progress info from task meta
    meta = result.info if isinstance(result.info, dict) else {}
    
    response = TaskProgressResponse(
        task_id=task_id,
        status=status,
        progress=meta.get("progress", 0) if status == TaskStatus.RUNNING else (100 if status == TaskStatus.SUCCESS else 0),
        current_step=meta.get("current_step", "Waiting to start"),
        steps_completed=meta.get("steps_completed", []),
        steps_remaining=meta.get("steps_remaining", []),
        started_at=result.date_done if result.date_done else None,
        completed_at=result.date_done if status in [TaskStatus.SUCCESS, TaskStatus.FAILURE] else None,
        error_message=str(result.result) if status == TaskStatus.FAILURE else None,
        result=result.result if status == TaskStatus.SUCCESS and isinstance(result.result, dict) else None
    )
    
    return response


@router.post(
    "/{task_id}/cancel",
    responses={
        404: {"model": ErrorResponse, "description": "Task not found"},
        409: {"model": ErrorResponse, "description": "Task cannot be cancelled"}
    },
    summary="Cancel Task",
    description="Cancel a running or pending task"
)
async def cancel_task(
    task_id: str,
    current_user: dict = Depends(require_roles(Role.ADMIN, Role.DEVOPS))
):
    """
    Cancel a task.
    
    Only ADMIN and DEVOPS roles can cancel tasks.
    Tasks that have already completed cannot be cancelled.
    """
    
    result = AsyncResult(task_id, app=celery_app)
    
    if result.state in ["SUCCESS", "FAILURE"]:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Task already completed with state: {result.state}"
        )
    
    # Revoke the task
    result.revoke(terminate=True)
    
    logger.info(
        f"Task cancelled: {task_id}",
        extra={
            "task_id": task_id,
            "user": current_user["email"]
        }
    )
    
    return {
        "task_id": task_id,
        "status": "cancelled",
        "message": "Task cancellation requested"
    }


@router.get(
    "",
    summary="List Tasks",
    description="List recent tasks with optional filtering"
)
async def list_tasks(
    status: Optional[str] = Query(None, description="Filter by status"),
    task_type: Optional[str] = Query(None, description="Filter by type (create, delete)"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(get_current_user)
):
    """
    List tasks with pagination.
    
    In production, this would query the database for task records.
    """
    
    # In production, query database
    return {
        "total": 0,
        "page": page,
        "page_size": page_size,
        "items": []
    }
