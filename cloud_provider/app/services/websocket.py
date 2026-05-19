"""
SSM Platform - WebSocket Manager
Real-time updates via WebSocket

Author: Platform Engineering Team
Date: 2024
"""

import json
import asyncio
from typing import Dict, Set, Optional
from datetime import datetime
from fastapi import WebSocket, WebSocketDisconnect
import redis.asyncio as aioredis

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class ConnectionManager:
    """Manages WebSocket connections and Redis pub/sub"""
    
    def __init__(self):
        # Active connections: channel -> set of websockets
        self.active_connections: Dict[str, Set[WebSocket]] = {}
        self._redis: Optional[aioredis.Redis] = None
        self._pubsub_task: Optional[asyncio.Task] = None
    
    async def get_redis(self) -> aioredis.Redis:
        """Get Redis connection"""
        if self._redis is None:
            self._redis = aioredis.from_url(
                settings.REDIS_URL,
                encoding="utf-8",
                decode_responses=True
            )
        return self._redis
    
    async def connect(self, websocket: WebSocket, channel: str) -> None:
        """Accept WebSocket connection and subscribe to channel"""
        await websocket.accept()
        
        if channel not in self.active_connections:
            self.active_connections[channel] = set()
        
        self.active_connections[channel].add(websocket)
        logger.info(f"WebSocket connected to channel: {channel}")
        
        # Send connection confirmation
        await websocket.send_json({
            "type": "connected",
            "channel": channel,
            "timestamp": datetime.utcnow().isoformat()
        })
    
    def disconnect(self, websocket: WebSocket, channel: str) -> None:
        """Remove WebSocket from channel"""
        if channel in self.active_connections:
            self.active_connections[channel].discard(websocket)
            if not self.active_connections[channel]:
                del self.active_connections[channel]
        logger.info(f"WebSocket disconnected from channel: {channel}")
    
    async def send_personal_message(self, message: dict, websocket: WebSocket) -> None:
        """Send message to specific WebSocket"""
        try:
            await websocket.send_json(message)
        except Exception as e:
            logger.error(f"Failed to send personal message: {e}")
    
    async def broadcast_to_channel(self, channel: str, message: dict) -> None:
        """Broadcast message to all connections in a channel"""
        if channel not in self.active_connections:
            return
        
        disconnected = set()
        for websocket in self.active_connections[channel]:
            try:
                await websocket.send_json(message)
            except Exception as e:
                logger.warning(f"Failed to send to websocket: {e}")
                disconnected.add(websocket)
        
        # Clean up disconnected
        for ws in disconnected:
            self.active_connections[channel].discard(ws)
    
    async def broadcast_all(self, message: dict) -> None:
        """Broadcast message to all connected clients"""
        for channel in list(self.active_connections.keys()):
            await self.broadcast_to_channel(channel, message)
    
    async def start_redis_listener(self) -> None:
        """Start listening to Redis pub/sub for messages"""
        if self._pubsub_task is not None:
            return
        
        self._pubsub_task = asyncio.create_task(self._redis_listener())
        logger.info("Started Redis pub/sub listener")
    
    async def _redis_listener(self) -> None:
        """Listen to Redis pub/sub and forward to WebSockets"""
        try:
            redis = await self.get_redis()
            pubsub = redis.pubsub()
            
            # Subscribe to patterns
            await pubsub.psubscribe("infrastructure:*", "user:*", "system:*")
            
            async for message in pubsub.listen():
                if message["type"] == "pmessage":
                    channel = message["channel"]
                    try:
                        data = json.loads(message["data"])
                        await self.broadcast_to_channel(channel, data)
                        
                        # Also broadcast system messages to all
                        if channel.startswith("system:"):
                            await self.broadcast_all(data)
                    except json.JSONDecodeError:
                        logger.warning(f"Invalid JSON in Redis message: {message['data']}")
                        
        except asyncio.CancelledError:
            logger.info("Redis listener cancelled")
        except Exception as e:
            logger.error(f"Redis listener error: {e}")
    
    async def stop_redis_listener(self) -> None:
        """Stop Redis pub/sub listener"""
        if self._pubsub_task:
            self._pubsub_task.cancel()
            try:
                await self._pubsub_task
            except asyncio.CancelledError:
                pass
            self._pubsub_task = None
        
        if self._redis:
            await self._redis.close()
            self._redis = None


# Global connection manager
manager = ConnectionManager()


def get_connection_manager() -> ConnectionManager:
    """Get the global connection manager"""
    return manager
