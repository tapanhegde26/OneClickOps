"""
SSM Platform - Logging Configuration
Structured logging for FastAPI

Author: Platform Engineering Team
Date: 2024
"""

import sys
import json
import logging
from datetime import datetime
from typing import Optional
from contextvars import ContextVar

from app.core.config import settings

# Context variables
request_id_ctx: ContextVar[Optional[str]] = ContextVar("request_id", default=None)
user_id_ctx: ContextVar[Optional[str]] = ContextVar("user_id", default=None)


class JSONFormatter(logging.Formatter):
    """JSON log formatter"""
    
    def format(self, record: logging.LogRecord) -> str:
        log_data = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
            "service": settings.APP_NAME,
            "environment": settings.ENVIRONMENT
        }
        
        # Add context
        if request_id_ctx.get():
            log_data["request_id"] = request_id_ctx.get()
        if user_id_ctx.get():
            log_data["user_id"] = user_id_ctx.get()
        
        # Add exception info
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)
        
        return json.dumps(log_data)


class TextFormatter(logging.Formatter):
    """Human-readable formatter"""
    
    COLORS = {
        "DEBUG": "\033[36m",
        "INFO": "\033[32m",
        "WARNING": "\033[33m",
        "ERROR": "\033[31m",
        "CRITICAL": "\033[35m",
        "RESET": "\033[0m"
    }
    
    def format(self, record: logging.LogRecord) -> str:
        color = self.COLORS.get(record.levelname, self.COLORS["RESET"])
        reset = self.COLORS["RESET"]
        
        timestamp = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        
        ctx_parts = []
        if request_id_ctx.get():
            ctx_parts.append(f"req={request_id_ctx.get()[:8]}")
        if user_id_ctx.get():
            ctx_parts.append(f"user={user_id_ctx.get()}")
        
        ctx_str = f" [{', '.join(ctx_parts)}]" if ctx_parts else ""
        
        return f"{timestamp} {color}{record.levelname:8}{reset}{ctx_str} {record.name}: {record.getMessage()}"


def setup_logging():
    """Configure application logging"""
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, settings.LOG_LEVEL.upper()))
    
    # Clear existing handlers
    root_logger.handlers.clear()
    
    # Choose formatter
    if settings.LOG_FORMAT == "json" or settings.ENVIRONMENT == "production":
        formatter = JSONFormatter()
    else:
        formatter = TextFormatter()
    
    # Console handler
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)
    root_logger.addHandler(handler)
    
    # Reduce noise from libraries
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("botocore").setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    """Get a logger instance"""
    return logging.getLogger(name)


def set_context(request_id: str = None, user_id: str = None):
    """Set logging context"""
    if request_id:
        request_id_ctx.set(request_id)
    if user_id:
        user_id_ctx.set(user_id)


def clear_context():
    """Clear logging context"""
    request_id_ctx.set(None)
    user_id_ctx.set(None)
