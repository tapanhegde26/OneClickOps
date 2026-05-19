"""
SSM Platform - WebSocket Endpoints
Real-time updates via WebSocket

Author: Platform Engineering Team
Date: 2024
"""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from typing import Optional

from app.services.websocket import get_connection_manager
from app.services.auth import decode_token
from app.core.logging import get_logger

logger = get_logger(__name__)

router = APIRouter()
manager = get_connection_manager()


@router.websocket("/ws/tasks/{task_id}")
async def websocket_task_updates(
    websocket: WebSocket,
    task_id: str,
    token: Optional[str] = Query(None)
):
    """
    WebSocket endpoint for real-time task updates.
    
    Connect to receive live progress updates for a specific task.
    
    Authentication:
    - Pass JWT token as query parameter: ?token=<jwt_token>
    - Or include in WebSocket headers (if supported by client)
    
    Messages received:
    - {"type": "connected", "channel": "...", "timestamp": "..."}
    - {"type": "progress", "task_id": "...", "progress": 50, "current_step": "..."}
    - {"type": "completion", "status": "success|failure", "details": {...}}
    """
    
    # Validate token (optional for demo)
    if token:
        try:
            payload = decode_token(token)
            user_id = payload.get("sub")
            logger.info(f"WebSocket authenticated: user={user_id}, task={task_id}")
        except Exception as e:
            logger.warning(f"WebSocket auth failed: {e}")
            await websocket.close(code=4001, reason="Invalid token")
            return
    
    channel = f"infrastructure:{task_id}"
    
    try:
        await manager.connect(websocket, channel)
        
        # Keep connection alive and handle incoming messages
        while True:
            try:
                # Wait for messages from client (ping/pong, etc.)
                data = await websocket.receive_json()
                
                if data.get("type") == "ping":
                    await websocket.send_json({"type": "pong"})
                    
            except WebSocketDisconnect:
                break
                
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
    finally:
        manager.disconnect(websocket, channel)


@router.websocket("/ws/user")
async def websocket_user_updates(
    websocket: WebSocket,
    token: str = Query(...)
):
    """
    WebSocket endpoint for user-specific updates.
    
    Connect to receive all updates for the authenticated user,
    including notifications about all their infrastructure.
    
    Requires authentication via token query parameter.
    """
    
    try:
        payload = decode_token(token)
        user_id = payload.get("sub")
    except Exception as e:
        logger.warning(f"WebSocket auth failed: {e}")
        await websocket.close(code=4001, reason="Invalid token")
        return
    
    channel = f"user:{user_id}"
    
    try:
        await manager.connect(websocket, channel)
        
        while True:
            try:
                data = await websocket.receive_json()
                
                if data.get("type") == "ping":
                    await websocket.send_json({"type": "pong"})
                    
            except WebSocketDisconnect:
                break
                
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
    finally:
        manager.disconnect(websocket, channel)


@router.websocket("/ws/system")
async def websocket_system_updates(websocket: WebSocket):
    """
    WebSocket endpoint for system-wide broadcasts.
    
    Connect to receive system announcements and status updates.
    No authentication required.
    """
    
    channel = "system:broadcast"
    
    try:
        await manager.connect(websocket, channel)
        
        while True:
            try:
                data = await websocket.receive_json()
                
                if data.get("type") == "ping":
                    await websocket.send_json({"type": "pong"})
                    
            except WebSocketDisconnect:
                break
                
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
    finally:
        manager.disconnect(websocket, channel)
