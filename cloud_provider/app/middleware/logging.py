"""
SSM Platform - Logging Middleware
Request/response logging for FastAPI

Author: Platform Engineering Team
Date: 2024
"""

import time
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from app.core.logging import get_logger, set_context, clear_context

logger = get_logger(__name__)


class LoggingMiddleware(BaseHTTPMiddleware):
    """Middleware for request/response logging"""
    
    # Paths to skip detailed logging
    SKIP_PATHS = {"/health", "/ready"}
    
    async def dispatch(self, request: Request, call_next):
        """Log request and response"""
        
        # Skip logging for health checks
        if request.url.path in self.SKIP_PATHS:
            return await call_next(request)
        
        # Get request ID
        request_id = getattr(request.state, "request_id", None)
        
        # Set logging context
        set_context(request_id=request_id)
        
        # Log request
        logger.info(
            f"Request: {request.method} {request.url.path}",
            extra={
                "method": request.method,
                "path": request.url.path,
                "query": str(request.query_params),
                "client_ip": self._get_client_ip(request),
                "user_agent": request.headers.get("user-agent", "")[:100]
            }
        )
        
        # Process request
        start_time = time.time()
        
        try:
            response = await call_next(request)
            
            # Calculate duration
            duration_ms = (time.time() - start_time) * 1000
            
            # Log response
            log_level = "warning" if response.status_code >= 400 else "info"
            getattr(logger, log_level)(
                f"Response: {response.status_code} ({duration_ms:.2f}ms)",
                extra={
                    "status_code": response.status_code,
                    "duration_ms": round(duration_ms, 2),
                    "method": request.method,
                    "path": request.url.path
                }
            )
            
            return response
            
        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            logger.error(
                f"Request failed: {str(e)} ({duration_ms:.2f}ms)",
                extra={
                    "error": str(e),
                    "duration_ms": round(duration_ms, 2),
                    "method": request.method,
                    "path": request.url.path
                },
                exc_info=True
            )
            raise
        finally:
            clear_context()
    
    def _get_client_ip(self, request: Request) -> str:
        """Get client IP address"""
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return request.client.host if request.client else "unknown"
