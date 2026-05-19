"""
SSM Platform - Core Dependencies
Dependency injection for FastAPI

Author: Platform Engineering Team
Date: 2024
"""

import redis.asyncio as redis
from typing import Optional, AsyncGenerator
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

# Security scheme
security = HTTPBearer(auto_error=False)

# Redis connection pool
_redis_pool: Optional[redis.Redis] = None


async def get_redis() -> AsyncGenerator[redis.Redis, None]:
    """Get Redis connection"""
    global _redis_pool
    
    if _redis_pool is None:
        _redis_pool = redis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True
        )
    
    try:
        yield _redis_pool
    except Exception as e:
        logger.error(f"Redis error: {e}")
        raise


async def check_redis() -> bool:
    """Check Redis connectivity"""
    try:
        r = redis.from_url(settings.REDIS_URL)
        await r.ping()
        await r.close()
        return True
    except Exception as e:
        logger.warning(f"Redis check failed: {e}")
        return False


def check_vault() -> bool:
    """Check Vault connectivity (disabled for minimal setup)"""
    # Vault is optional in minimal setup
    vault_enabled = getattr(settings, 'VAULT_ENABLED', True)
    if not vault_enabled:
        return True
    
    try:
        import hvac
        client = hvac.Client(url=settings.VAULT_ADDR, token=settings.VAULT_TOKEN)
        return client.is_authenticated()
    except Exception as e:
        logger.warning(f"Vault check failed: {e}")
        return False
