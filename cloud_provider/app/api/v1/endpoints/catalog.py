"""
SSM Platform - Catalog API Endpoints
Phase 4: Platform Engineering

API endpoints for service catalog, cost estimation, and lifecycle management.

Author: Platform Engineering Team
Date: 2024
"""

from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.services.auth import get_current_user
from app.services.catalog import (
    get_service_catalog,
    get_cost_estimator,
    get_lifecycle_manager,
    TemplateCategory,
    LifecyclePolicy,
    LifecycleAction
)
from app.providers import CloudProvider

router = APIRouter(prefix="/catalog", tags=["Catalog"])


# Request/Response Models
class TemplateListResponse(BaseModel):
    templates: List[dict]
    total: int


class CostEstimateRequest(BaseModel):
    cloud_provider: str = Field(default="aws", description="Cloud provider")
    environment_size: str = Field(default="small", description="Environment size")
    node_count: Optional[int] = Field(default=None, description="Override node count")
    enable_database: bool = Field(default=True, description="Include database")
    database_size: str = Field(default="small", description="Database size")
    storage_gb: int = Field(default=100, description="Storage per node in GB")


class CostComparisonResponse(BaseModel):
    estimates: dict
    recommended: str
    savings_potential: dict


class LifecyclePolicyRequest(BaseModel):
    ttl_hours: Optional[int] = None
    auto_stop_enabled: bool = False
    auto_stop_schedule: Optional[str] = None
    auto_start_schedule: Optional[str] = None
    weekend_shutdown: bool = False
    idle_timeout_minutes: Optional[int] = None


class ExtendTTLRequest(BaseModel):
    hours: Optional[int] = None


class ScheduleActionRequest(BaseModel):
    action: str
    scheduled_at: str


# Template Endpoints
@router.get("/templates", response_model=TemplateListResponse)
async def list_templates(
    category: Optional[str] = Query(None, description="Filter by category"),
    tags: Optional[str] = Query(None, description="Filter by tags (comma-separated)"),
    current_user: dict = Depends(get_current_user)
):
    """List available environment templates"""
    catalog = get_service_catalog()
    
    category_filter = None
    if category:
        try:
            category_filter = TemplateCategory(category)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid category: {category}")
    
    tags_filter = tags.split(",") if tags else None
    
    templates = catalog.list_templates(
        category=category_filter,
        tags=tags_filter
    )
    
    return TemplateListResponse(
        templates=[t.to_dict() for t in templates],
        total=len(templates)
    )


@router.get("/templates/{template_id}")
async def get_template(
    template_id: str,
    current_user: dict = Depends(get_current_user)
):
    """Get template details"""
    catalog = get_service_catalog()
    template = catalog.get_template(template_id)
    
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    
    return template.to_dict()


@router.get("/templates/{template_id}/backstage")
async def get_backstage_template(
    template_id: str,
    current_user: dict = Depends(get_current_user)
):
    """Get template in Backstage format"""
    catalog = get_service_catalog()
    template = catalog.get_template(template_id)
    
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    
    return template.to_backstage_template()


@router.post("/templates/{template_id}/validate")
async def validate_template_parameters(
    template_id: str,
    parameters: dict,
    current_user: dict = Depends(get_current_user)
):
    """Validate parameters against template"""
    catalog = get_service_catalog()
    errors = catalog.validate_parameters(template_id, parameters)
    
    return {
        "valid": len(errors) == 0,
        "errors": errors
    }


# Cost Estimation Endpoints
@router.post("/cost-estimate")
async def estimate_cost(
    request: CostEstimateRequest,
    current_user: dict = Depends(get_current_user)
):
    """Estimate infrastructure cost"""
    estimator = get_cost_estimator()
    
    try:
        provider = CloudProvider(request.cloud_provider)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid provider: {request.cloud_provider}")
    
    estimate = estimator.estimate(
        provider=provider,
        region="us-east-1",  # Default region
        environment_size=request.environment_size,
        node_count=request.node_count,
        enable_database=request.enable_database,
        database_size=request.database_size,
        storage_gb=request.storage_gb
    )
    
    return estimate.to_dict()


@router.get("/cost-compare")
async def compare_costs(
    environment_size: str = Query(default="small"),
    node_count: Optional[int] = Query(default=None),
    enable_database: bool = Query(default=True),
    current_user: dict = Depends(get_current_user)
):
    """Compare costs across cloud providers"""
    estimator = get_cost_estimator()
    
    estimates = estimator.compare_providers(
        environment_size=environment_size,
        node_count=node_count,
        enable_database=enable_database
    )
    
    # Find cheapest
    totals = {k: v.total for k, v in estimates.items()}
    cheapest = min(totals, key=totals.get)
    
    # Calculate savings
    max_cost = max(totals.values())
    savings = {k: round(max_cost - v, 2) for k, v in totals.items()}
    
    return CostComparisonResponse(
        estimates={k: v.to_dict() for k, v in estimates.items()},
        recommended=cheapest,
        savings_potential=savings
    )


@router.get("/cost-annual")
async def estimate_annual_cost(
    cloud_provider: str = Query(default="aws"),
    environment_size: str = Query(default="small"),
    current_user: dict = Depends(get_current_user)
):
    """Estimate annual costs with reserved instance savings"""
    estimator = get_cost_estimator()
    
    try:
        provider = CloudProvider(cloud_provider)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid provider: {cloud_provider}")
    
    return estimator.estimate_annual(
        provider=provider,
        region="us-east-1",
        environment_size=environment_size
    )


# Lifecycle Management Endpoints
@router.get("/lifecycle/{infrastructure_id}")
async def get_lifecycle(
    infrastructure_id: str,
    current_user: dict = Depends(get_current_user)
):
    """Get lifecycle status for an infrastructure"""
    manager = get_lifecycle_manager()
    lifecycle = manager.get_lifecycle(infrastructure_id)
    
    if not lifecycle:
        raise HTTPException(status_code=404, detail="Lifecycle not found")
    
    return lifecycle.to_dict()


@router.put("/lifecycle/{infrastructure_id}/policy")
async def update_lifecycle_policy(
    infrastructure_id: str,
    request: LifecyclePolicyRequest,
    current_user: dict = Depends(get_current_user)
):
    """Update lifecycle policy"""
    manager = get_lifecycle_manager()
    lifecycle = manager.get_lifecycle(infrastructure_id)
    
    if not lifecycle:
        raise HTTPException(status_code=404, detail="Lifecycle not found")
    
    # Update policy
    lifecycle.policy = LifecyclePolicy(
        ttl_hours=request.ttl_hours,
        auto_stop_enabled=request.auto_stop_enabled,
        auto_stop_schedule=request.auto_stop_schedule,
        auto_start_schedule=request.auto_start_schedule,
        weekend_shutdown=request.weekend_shutdown,
        idle_timeout_minutes=request.idle_timeout_minutes
    )
    
    return lifecycle.to_dict()


@router.post("/lifecycle/{infrastructure_id}/extend")
async def extend_ttl(
    infrastructure_id: str,
    request: ExtendTTLRequest,
    current_user: dict = Depends(get_current_user)
):
    """Extend environment TTL"""
    manager = get_lifecycle_manager()
    
    result = manager.extend_ttl(
        infrastructure_id=infrastructure_id,
        hours=request.hours,
        user_id=current_user.get("user_id")
    )
    
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["error"])
    
    return result


@router.post("/lifecycle/{infrastructure_id}/schedule")
async def schedule_action(
    infrastructure_id: str,
    request: ScheduleActionRequest,
    current_user: dict = Depends(get_current_user)
):
    """Schedule a lifecycle action"""
    from datetime import datetime
    
    manager = get_lifecycle_manager()
    
    try:
        action = LifecycleAction(request.action)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid action: {request.action}")
    
    try:
        scheduled_at = datetime.fromisoformat(request.scheduled_at)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid datetime format")
    
    result = manager.schedule_action(
        infrastructure_id=infrastructure_id,
        action=action,
        scheduled_at=scheduled_at,
        user_id=current_user.get("user_id")
    )
    
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["error"])
    
    return result


@router.delete("/lifecycle/{infrastructure_id}/schedule")
async def cancel_scheduled_action(
    infrastructure_id: str,
    current_user: dict = Depends(get_current_user)
):
    """Cancel a scheduled action"""
    manager = get_lifecycle_manager()
    
    result = manager.cancel_scheduled_action(
        infrastructure_id=infrastructure_id,
        user_id=current_user.get("user_id")
    )
    
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["error"])
    
    return result


@router.get("/lifecycle/{infrastructure_id}/events")
async def get_lifecycle_events(
    infrastructure_id: str,
    limit: int = Query(default=50, le=100),
    current_user: dict = Depends(get_current_user)
):
    """Get lifecycle events"""
    manager = get_lifecycle_manager()
    events = manager.get_events(infrastructure_id, limit=limit)
    
    return {"events": events, "total": len(events)}


@router.get("/lifecycle/expiring")
async def get_expiring_environments(
    within_hours: int = Query(default=24, le=168),
    current_user: dict = Depends(get_current_user)
):
    """Get environments expiring soon"""
    manager = get_lifecycle_manager()
    expiring = manager.get_expiring_environments(within_hours=within_hours)
    
    return {
        "environments": [e.to_dict() for e in expiring],
        "total": len(expiring)
    }
