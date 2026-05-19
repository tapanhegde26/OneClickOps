"""
SSM Platform - Observability API Endpoints
Phase 4: Platform Engineering

API endpoints for metrics, health checks, and tracing.

Author: Platform Engineering Team
Date: 2024
"""

from typing import Optional
from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel

from app.services.auth import get_current_user
from app.services.observability import get_observability

router = APIRouter(prefix="/observability", tags=["Observability"])


class HealthResponse(BaseModel):
    status: str
    checks: dict
    timestamp: str


# Health Endpoints
@router.get("/health", response_model=HealthResponse)
async def health_check():
    """Get system health status"""
    obs = get_observability()
    return await obs.health.check_all()


@router.get("/health/live")
async def liveness_probe():
    """Kubernetes liveness probe"""
    return {"status": "ok"}


@router.get("/health/ready")
async def readiness_probe():
    """Kubernetes readiness probe"""
    obs = get_observability()
    health = await obs.health.check_all()
    
    if health["status"] == "healthy":
        return {"status": "ready"}
    else:
        return Response(
            content='{"status": "not_ready"}',
            status_code=503,
            media_type="application/json"
        )


# Metrics Endpoints
@router.get("/metrics")
async def get_metrics(
    format: str = Query(default="json", description="Output format: json or prometheus")
):
    """Get application metrics"""
    obs = get_observability()
    
    if format == "prometheus":
        return Response(
            content=obs.metrics.export_prometheus(),
            media_type="text/plain"
        )
    
    return obs.metrics.get_metrics()


@router.get("/metrics/prometheus")
async def prometheus_metrics():
    """Prometheus-compatible metrics endpoint"""
    obs = get_observability()
    return Response(
        content=obs.metrics.export_prometheus(),
        media_type="text/plain; version=0.0.4"
    )


# Tracing Endpoints
@router.get("/traces")
async def list_traces(
    limit: int = Query(default=100, le=500),
    current_user: dict = Depends(get_current_user)
):
    """List recent traces"""
    obs = get_observability()
    traces = obs.tracing.get_recent_traces(limit=limit)
    
    return {
        "traces": traces,
        "total": len(traces)
    }


@router.get("/traces/{trace_id}")
async def get_trace(
    trace_id: str,
    current_user: dict = Depends(get_current_user)
):
    """Get trace details"""
    obs = get_observability()
    trace = obs.tracing.get_trace(trace_id)
    
    if not trace:
        return {"error": "Trace not found"}
    
    return {
        "trace_id": trace_id,
        "spans": trace
    }
