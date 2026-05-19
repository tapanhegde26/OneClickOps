"""
SSM Platform - Infrastructure Endpoints
Infrastructure provisioning API - Multi-Cloud Support

Author: Platform Engineering Team
Date: 2024
"""

import uuid
from datetime import datetime
from typing import Optional, List
from fastapi import APIRouter, HTTPException, status, Depends, Query

from app.models.requests import CreateInfrastructureRequest, DeleteInfrastructureRequest
from app.models.responses import (
    CreateInfrastructureResponse,
    DeleteInfrastructureResponse,
    InfrastructureDetails,
    InfrastructureListResponse,
    TaskStatus,
    ErrorResponse
)
from app.services.auth import (
    get_current_user,
    require_roles,
    can_create_infrastructure,
    can_delete_infrastructure,
    Role
)
from app.tasks.infrastructure import create_infrastructure, delete_infrastructure
from app.providers import CloudProvider, ProviderRegistry
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

router = APIRouter()


@router.get(
    "/providers",
    summary="List Cloud Providers",
    description="List all supported cloud providers and their capabilities"
)
async def list_providers(current_user: dict = Depends(get_current_user)):
    """List available cloud providers"""
    providers = []
    
    for provider in ProviderRegistry.list_providers():
        provider_class = ProviderRegistry.get_provider_class(provider)
        providers.append({
            "name": provider.value,
            "display_name": provider.value.upper(),
            "supported_regions": provider_class({}).supported_regions,
            "supported_kubernetes_versions": provider_class({}).supported_kubernetes_versions
        })
    
    return {"providers": providers}


@router.get(
    "/providers/{provider_name}/regions",
    summary="List Provider Regions",
    description="List supported regions for a cloud provider"
)
async def list_provider_regions(
    provider_name: str,
    current_user: dict = Depends(get_current_user)
):
    """List regions for a specific provider"""
    try:
        provider = CloudProvider(provider_name.lower())
        provider_class = ProviderRegistry.get_provider_class(provider)
        return {
            "provider": provider_name,
            "regions": provider_class({}).supported_regions
        }
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown provider: {provider_name}"
        )


@router.get(
    "/cost-estimate",
    summary="Estimate Infrastructure Cost",
    description="Get cost estimate for infrastructure across providers"
)
async def estimate_cost(
    cloud_provider: str = Query("aws", description="Cloud provider"),
    environment_size: str = Query("small", description="Environment size"),
    node_count: int = Query(3, ge=1, le=20, description="Number of nodes"),
    enable_database: bool = Query(True, description="Include database"),
    database_size: str = Query("small", description="Database size"),
    current_user: dict = Depends(get_current_user)
):
    """Estimate monthly cost for infrastructure"""
    
    # Cost estimates per provider (simplified)
    node_costs = {
        "aws": {"small": 150, "medium": 300, "large": 600},
        "azure": {"small": 140, "medium": 280, "large": 560},
        "gcp": {"small": 120, "medium": 240, "large": 480}
    }
    
    db_costs = {
        "aws": {"small": 100, "medium": 250, "large": 500},
        "azure": {"small": 90, "medium": 220, "large": 450},
        "gcp": {"small": 80, "medium": 200, "large": 400}
    }
    
    control_plane_costs = {"aws": 73, "azure": 0, "gcp": 0}
    
    provider = cloud_provider.lower()
    if provider not in node_costs:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown provider: {cloud_provider}"
        )
    
    compute_cost = node_costs[provider].get(environment_size, 150) * node_count
    control_plane = control_plane_costs.get(provider, 0)
    db_cost = db_costs[provider].get(database_size, 100) if enable_database else 0
    
    return {
        "provider": provider,
        "currency": "USD",
        "period": "monthly",
        "breakdown": {
            "control_plane": control_plane,
            "compute": compute_cost,
            "database": db_cost
        },
        "total": control_plane + compute_cost + db_cost,
        "note": "Estimates are approximate and may vary based on actual usage"
    }


@router.post(
    "",
    response_model=CreateInfrastructureResponse,
    status_code=status.HTTP_202_ACCEPTED,
    responses={
        403: {"model": ErrorResponse, "description": "Insufficient permissions"},
        422: {"model": ErrorResponse, "description": "Validation error"}
    },
    summary="Create Infrastructure",
    description="Create new infrastructure on AWS, Azure, or GCP. Returns immediately with task ID for tracking."
)
async def create_infra(
    request: CreateInfrastructureRequest,
    current_user: dict = Depends(get_current_user)
):
    """
    Create new infrastructure asynchronously.
    
    Supports multiple cloud providers:
    - **AWS**: Creates EKS cluster with RDS PostgreSQL
    - **Azure**: Creates AKS cluster with Azure PostgreSQL
    - **GCP**: Creates GKE cluster with Cloud SQL
    
    Use the returned task_id to track progress via:
    - GET /api/v1/tasks/{task_id} - Poll for status
    - WebSocket /ws/tasks/{task_id} - Real-time updates
    """
    
    # Check permissions
    if not can_create_infrastructure(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have permission to create infrastructure"
        )
    
    # Check environment permission
    user_roles = current_user.get("roles", [])
    from app.services.auth import ROLE_PERMISSIONS, EnvironmentPermission
    
    has_env_permission = False
    for role in user_roles:
        permissions = ROLE_PERMISSIONS.get(role, {})
        allowed_envs = permissions.get("environments", [])
        if EnvironmentPermission(request.environment_type.value) in allowed_envs:
            has_env_permission = True
            break
    
    if not has_env_permission:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"You don't have permission for environment type: {request.environment_type.value}"
        )
    
    # Generate IDs
    request_id = str(uuid.uuid4())
    infrastructure_id = str(uuid.uuid4())
    
    # Prepare config
    config = request.model_dump()
    config["cloud_provider"] = request.cloud_provider.value
    config["platform_version"] = request.platform_version.value
    config["environment_size"] = request.environment_size.value
    config["environment_type"] = request.environment_type.value
    
    # Queue the task
    task = create_infrastructure.delay(
        request_id=request_id,
        infrastructure_id=infrastructure_id,
        config=config,
        user_id=current_user["user_id"]
    )
    
    logger.info(
        f"Infrastructure creation queued: {infrastructure_id}",
        extra={
            "infrastructure_id": infrastructure_id,
            "task_id": task.id,
            "cloud_provider": request.cloud_provider.value,
            "customer": request.customer_name,
            "environment": request.environment_name,
            "user": current_user["email"]
        }
    )
    
    return CreateInfrastructureResponse(
        request_id=request_id,
        task_id=task.id,
        status=TaskStatus.PENDING,
        message=f"Infrastructure creation task queued for {request.cloud_provider.value.upper()}",
        estimated_minutes=30,
        tracking_url=f"/api/v1/tasks/{task.id}",
        websocket_url=f"/ws/tasks/{task.id}"
    )


@router.get(
    "",
    response_model=InfrastructureListResponse,
    summary="List Infrastructure",
    description="List all infrastructure with optional filtering"
)
async def list_infrastructure(
    cloud_provider: Optional[str] = Query(None, description="Filter by cloud provider"),
    customer_name: Optional[str] = Query(None, description="Filter by customer"),
    environment_type: Optional[str] = Query(None, description="Filter by environment type"),
    status: Optional[str] = Query(None, description="Filter by status"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    current_user: dict = Depends(get_current_user)
):
    """
    List infrastructure with pagination and filtering.
    
    Users can only see infrastructure they have permission to access
    based on their role and environment permissions.
    """
    
    # In production, query database with filters
    # For demo, return empty list
    
    return InfrastructureListResponse(
        total=0,
        page=page,
        page_size=page_size,
        items=[]
    )


@router.get(
    "/{infrastructure_id}",
    response_model=InfrastructureDetails,
    responses={
        404: {"model": ErrorResponse, "description": "Infrastructure not found"}
    },
    summary="Get Infrastructure Details",
    description="Get detailed information about specific infrastructure"
)
async def get_infrastructure(
    infrastructure_id: str,
    current_user: dict = Depends(get_current_user)
):
    """Get infrastructure details by ID"""
    
    # In production, query database
    # For demo, return 404
    
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Infrastructure not found: {infrastructure_id}"
    )


@router.delete(
    "/{infrastructure_id}",
    response_model=DeleteInfrastructureResponse,
    status_code=status.HTTP_202_ACCEPTED,
    responses={
        403: {"model": ErrorResponse, "description": "Insufficient permissions"},
        404: {"model": ErrorResponse, "description": "Infrastructure not found"}
    },
    summary="Delete Infrastructure",
    description="Delete infrastructure. Returns immediately with task ID for tracking."
)
async def delete_infra(
    infrastructure_id: str,
    request: DeleteInfrastructureRequest = None,
    current_user: dict = Depends(get_current_user)
):
    """
    Delete infrastructure asynchronously.
    
    This endpoint queues the deletion task and returns immediately.
    Use the returned task_id to track progress.
    """
    
    # Check permissions
    if not can_delete_infrastructure(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have permission to delete infrastructure"
        )
    
    # In production, verify infrastructure exists and user has access
    
    request_id = str(uuid.uuid4())
    force = request.force if request else False
    
    # Queue the task
    task = delete_infrastructure.delay(
        request_id=request_id,
        infrastructure_id=infrastructure_id,
        config={},
        user_id=current_user["user_id"],
        force=force
    )
    
    logger.info(
        f"Infrastructure deletion queued: {infrastructure_id}",
        extra={
            "infrastructure_id": infrastructure_id,
            "task_id": task.id,
            "force": force,
            "user": current_user["email"]
        }
    )
    
    return DeleteInfrastructureResponse(
        request_id=request_id,
        task_id=task.id,
        status=TaskStatus.PENDING,
        message="Infrastructure deletion task queued successfully"
    )
