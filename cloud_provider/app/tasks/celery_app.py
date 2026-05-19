"""
SSM Platform - Celery Configuration
Phase 2: Async & Scalability

Author: Platform Engineering Team
Date: 2024
"""

from celery import Celery
from kombu import Queue, Exchange

from app.core.config import settings

# Create Celery app
celery_app = Celery(
    "ssm_platform",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=[
        "app.tasks.infrastructure",
        "app.tasks.notifications"
    ]
)

# Celery configuration
celery_app.conf.update(
    # Task settings
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    
    # Task execution
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    task_time_limit=3600,  # 1 hour hard limit
    task_soft_time_limit=3300,  # 55 min soft limit
    
    # Worker settings
    worker_prefetch_multiplier=1,
    worker_concurrency=4,
    
    # Result backend
    result_expires=86400,  # 24 hours
    result_extended=True,
    
    # Task routing
    task_default_queue="default",
    task_queues=(
        Queue("default", Exchange("default"), routing_key="default"),
        Queue("infrastructure", Exchange("infrastructure"), routing_key="infrastructure.#"),
        Queue("notifications", Exchange("notifications"), routing_key="notifications.#"),
    ),
    task_routes={
        "app.tasks.infrastructure.*": {"queue": "infrastructure"},
        "app.tasks.notifications.*": {"queue": "notifications"},
    },
    
    # Beat scheduler (for periodic tasks)
    beat_schedule={
        "cleanup-expired-infrastructure": {
            "task": "app.tasks.infrastructure.cleanup_expired",
            "schedule": 3600.0,  # Every hour
        },
        "health-check-infrastructures": {
            "task": "app.tasks.infrastructure.health_check_all",
            "schedule": 300.0,  # Every 5 minutes
        },
    },
)


def get_celery_app() -> Celery:
    """Get Celery app instance"""
    return celery_app
