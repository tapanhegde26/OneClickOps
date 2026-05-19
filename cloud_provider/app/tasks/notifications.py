"""
SSM Platform - Notification Tasks
Celery tasks for notifications and WebSocket updates

Author: Platform Engineering Team
Date: 2024
"""

import json
from typing import Dict, Any, Optional
from celery import shared_task
import redis.asyncio as aioredis

from app.tasks.celery_app import celery_app
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


@celery_app.task(name="app.tasks.notifications.send_completion_notification")
def send_completion_notification(
    user_id: str,
    infrastructure_id: str,
    status: str,
    details: Dict[str, Any]
) -> Dict[str, Any]:
    """Send completion notification via WebSocket and email"""
    
    logger.info(f"Sending completion notification for {infrastructure_id} to {user_id}")
    
    # Publish to Redis for WebSocket subscribers
    _publish_websocket_update(
        channel=f"infrastructure:{infrastructure_id}",
        message={
            "type": "completion",
            "infrastructure_id": infrastructure_id,
            "status": status,
            "details": details
        }
    )
    
    # Also publish to user's channel
    _publish_websocket_update(
        channel=f"user:{user_id}",
        message={
            "type": "infrastructure_update",
            "infrastructure_id": infrastructure_id,
            "status": status
        }
    )
    
    # In production, also send email notification
    # _send_email_notification(user_id, infrastructure_id, status, details)
    
    return {"sent": True, "user_id": user_id, "infrastructure_id": infrastructure_id}


@celery_app.task(name="app.tasks.notifications.send_progress_update")
def send_progress_update(
    infrastructure_id: str,
    task_id: str,
    progress: int,
    current_step: str,
    message: Optional[str] = None
) -> Dict[str, Any]:
    """Send progress update via WebSocket"""
    
    _publish_websocket_update(
        channel=f"infrastructure:{infrastructure_id}",
        message={
            "type": "progress",
            "task_id": task_id,
            "progress": progress,
            "current_step": current_step,
            "message": message
        }
    )
    
    return {"sent": True, "progress": progress}


@celery_app.task(name="app.tasks.notifications.broadcast_system_message")
def broadcast_system_message(
    message: str,
    level: str = "info"
) -> Dict[str, Any]:
    """Broadcast system message to all connected clients"""
    
    _publish_websocket_update(
        channel="system:broadcast",
        message={
            "type": "system",
            "level": level,
            "message": message
        }
    )
    
    return {"broadcast": True}


def _publish_websocket_update(channel: str, message: Dict[str, Any]) -> None:
    """Publish message to Redis pub/sub for WebSocket distribution"""
    import redis
    
    try:
        r = redis.from_url(settings.REDIS_URL)
        r.publish(channel, json.dumps(message))
        r.close()
        logger.debug(f"Published to {channel}: {message.get('type')}")
    except Exception as e:
        logger.error(f"Failed to publish WebSocket update: {e}")


def _send_email_notification(
    user_id: str,
    infrastructure_id: str,
    status: str,
    details: Dict[str, Any]
) -> None:
    """Send email notification (placeholder)"""
    # In production, integrate with email service (SES, SendGrid, etc.)
    logger.info(f"Would send email to user {user_id} about {infrastructure_id}")
