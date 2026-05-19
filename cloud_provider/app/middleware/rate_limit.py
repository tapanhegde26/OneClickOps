"""
SSM Platform - Rate Limiting Middleware
Token bucket rate limiting with Redis

Author: Platform Engineering Team
Date: 2024
"""

import time
from typing import Optional, Tuple
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
import redis

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class RateLimiter:
    """Token bucket rate limiter using Redis"""
    
    def __init__(
        self,
        redis_url: str,
        requests_per_window: int = 100,
        window_seconds: int = 60
    ):
        self.redis_url = redis_url
        self.requests_per_window = requests_per_window
        self.window_seconds = window_seconds
        self._redis: Optional[redis.Redis] = None
    
    @property
    def redis(self) -> redis.Redis:
        """Get Redis connection"""
        if self._redis is None:
            self._redis = redis.from_url(self.redis_url)
        return self._redis
    
    def _get_key(self, identifier: str) -> str:
        """Generate Redis key for rate limiting"""
        return f"ratelimit:{identifier}"
    
    def is_allowed(self, identifier: str) -> Tuple[bool, dict]:
        """
        Check if request is allowed under rate limit
        
        Returns:
            Tuple of (is_allowed, rate_limit_info)
        """
        key = self._get_key(identifier)
        now = time.time()
        window_start = now - self.window_seconds
        
        try:
            pipe = self.redis.pipeline()
            
            # Remove old entries
            pipe.zremrangebyscore(key, 0, window_start)
            
            # Count current requests
            pipe.zcard(key)
            
            # Add current request
            pipe.zadd(key, {str(now): now})
            
            # Set expiry
            pipe.expire(key, self.window_seconds)
            
            results = pipe.execute()
            current_count = results[1]
            
            remaining = max(0, self.requests_per_window - current_count - 1)
            reset_time = int(now + self.window_seconds)
            
            info = {
                "limit": self.requests_per_window,
                "remaining": remaining,
                "reset": reset_time,
                "window": self.window_seconds
            }
            
            if current_count >= self.requests_per_window:
                # Remove the request we just added
                self.redis.zrem(key, str(now))
                return False, info
            
            return True, info
            
        except redis.RedisError as e:
            logger.warning(f"Rate limiter Redis error: {e}")
            # Fail open - allow request if Redis is unavailable
            return True, {
                "limit": self.requests_per_window,
                "remaining": -1,
                "reset": 0,
                "window": self.window_seconds,
                "error": "Rate limiter unavailable"
            }


class RateLimitMiddleware(BaseHTTPMiddleware):
    """FastAPI middleware for rate limiting"""
    
    # Paths exempt from rate limiting
    EXEMPT_PATHS = {"/health", "/ready", "/api/docs", "/api/redoc", "/api/openapi.json"}
    
    def __init__(self, app):
        super().__init__(app)
        self.limiter = RateLimiter(
            redis_url=settings.REDIS_URL,
            requests_per_window=settings.RATE_LIMIT_REQUESTS,
            window_seconds=settings.RATE_LIMIT_WINDOW
        )
    
    async def dispatch(self, request: Request, call_next):
        """Process request through rate limiter"""
        
        # Skip rate limiting for exempt paths
        if request.url.path in self.EXEMPT_PATHS:
            return await call_next(request)
        
        # Skip WebSocket connections
        if request.url.path.startswith("/ws"):
            return await call_next(request)
        
        # Get identifier (prefer user ID from token, fallback to IP)
        identifier = self._get_identifier(request)
        
        # Check rate limit
        allowed, info = self.limiter.is_allowed(identifier)
        
        if not allowed:
            logger.warning(f"Rate limit exceeded for {identifier}")
            return JSONResponse(
                status_code=429,
                content={
                    "error": "Rate limit exceeded",
                    "code": "RATE_LIMIT_EXCEEDED",
                    "retry_after": info["reset"] - int(time.time()),
                    "limit": info["limit"],
                    "window": info["window"]
                },
                headers={
                    "X-RateLimit-Limit": str(info["limit"]),
                    "X-RateLimit-Remaining": str(info["remaining"]),
                    "X-RateLimit-Reset": str(info["reset"]),
                    "Retry-After": str(info["reset"] - int(time.time()))
                }
            )
        
        # Process request
        response = await call_next(request)
        
        # Add rate limit headers
        response.headers["X-RateLimit-Limit"] = str(info["limit"])
        response.headers["X-RateLimit-Remaining"] = str(info["remaining"])
        response.headers["X-RateLimit-Reset"] = str(info["reset"])
        
        return response
    
    def _get_identifier(self, request: Request) -> str:
        """Get unique identifier for rate limiting"""
        # Try to get user ID from request state (set by auth middleware)
        user_id = getattr(request.state, "user_id", None)
        if user_id:
            return f"user:{user_id}"
        
        # Fallback to IP address
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            ip = forwarded.split(",")[0].strip()
        else:
            ip = request.client.host if request.client else "unknown"
        
        return f"ip:{ip}"
