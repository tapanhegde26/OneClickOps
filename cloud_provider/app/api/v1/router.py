"""
SSM Platform - API Router
Main API router aggregating all endpoints

Author: Platform Engineering Team
Date: 2024
"""

from fastapi import APIRouter

from app.api.v1.endpoints import auth, infrastructure, tasks, websocket, catalog, observability

api_router = APIRouter()

# Include endpoint routers
api_router.include_router(
    auth.router,
    prefix="/auth",
    tags=["Authentication"]
)

api_router.include_router(
    infrastructure.router,
    prefix="/infrastructure",
    tags=["Infrastructure"]
)

api_router.include_router(
    tasks.router,
    prefix="/tasks",
    tags=["Tasks"]
)

api_router.include_router(
    websocket.router,
    tags=["WebSocket"]
)

# Phase 4: Platform Engineering endpoints
api_router.include_router(
    catalog.router,
    tags=["Catalog"]
)

api_router.include_router(
    observability.router,
    tags=["Observability"]
)
