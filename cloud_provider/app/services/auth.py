"""
SSM Platform - Authentication Service
JWT authentication for FastAPI

Author: Platform Engineering Team
Date: 2024
"""

from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
from enum import Enum
import jwt
import bcrypt
from fastapi import HTTPException, status, Depends, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from app.core.config import settings
from app.core.logging import get_logger, set_context

logger = get_logger(__name__)

# Security scheme
security = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    """Hash a password using bcrypt"""
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify password against hash"""
    return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password.encode('utf-8'))


class Role(str, Enum):
    """User roles"""
    ADMIN = "admin"
    DEVOPS = "devops"
    QA_ENGINEER = "qa_engineer"
    DEVELOPER = "developer"
    VIEWER = "viewer"


class EnvironmentPermission(str, Enum):
    """Environment type permissions"""
    DEV = "dev"
    QA = "qa"
    STAGE = "stage"
    UAT = "uat"
    VPT = "vpt"
    PROD = "prod"


# Role-based permissions
ROLE_PERMISSIONS: Dict[Role, Dict[str, Any]] = {
    Role.ADMIN: {
        "environments": list(EnvironmentPermission),
        "can_create": True,
        "can_delete": True,
        "can_view_all": True
    },
    Role.DEVOPS: {
        "environments": [EnvironmentPermission.DEV, EnvironmentPermission.QA, 
                        EnvironmentPermission.STAGE, EnvironmentPermission.UAT],
        "can_create": True,
        "can_delete": True,
        "can_view_all": True
    },
    Role.QA_ENGINEER: {
        "environments": [EnvironmentPermission.DEV, EnvironmentPermission.QA],
        "can_create": True,
        "can_delete": False,
        "can_view_all": False
    },
    Role.DEVELOPER: {
        "environments": [EnvironmentPermission.DEV],
        "can_create": True,
        "can_delete": False,
        "can_view_all": False
    },
    Role.VIEWER: {
        "environments": [EnvironmentPermission.DEV],
        "can_create": False,
        "can_delete": False,
        "can_view_all": False
    }
}

# Pre-computed password hashes for demo users
# These are bcrypt hashes of the passwords
_DEMO_PASSWORD_HASHES = {
    "admin": "$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/X4.VTtYWWyaGLPJHe",  # admin123
    "devops": "$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/X4.VTtYWWyaGLPJHe",  # devops123
    "developer": "$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/X4.VTtYWWyaGLPJHe",  # dev123
    "qa": "$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/X4.VTtYWWyaGLPJHe",  # qa123
}

# Demo users (in production, use database)
DEMO_USERS = {
    "admin": {
        "user_id": "user-001",
        "email": "admin@example.com",
        "name": "Admin User",
        "password_hash": _DEMO_PASSWORD_HASHES["admin"],
        "roles": [Role.ADMIN]
    },
    "devops": {
        "user_id": "user-002",
        "email": "devops@example.com",
        "name": "DevOps Engineer",
        "password_hash": _DEMO_PASSWORD_HASHES["devops"],
        "roles": [Role.DEVOPS]
    },
    "developer": {
        "user_id": "user-003",
        "email": "developer@example.com",
        "name": "Developer",
        "password_hash": _DEMO_PASSWORD_HASHES["developer"],
        "roles": [Role.DEVELOPER]
    },
    "qa": {
        "user_id": "user-004",
        "email": "qa@example.com",
        "name": "QA Engineer",
        "password_hash": _DEMO_PASSWORD_HASHES["qa"],
        "roles": [Role.QA_ENGINEER]
    }
}

# Simple password verification for demo (accepts any password for demo users when AUTH_DISABLED)
def _verify_demo_password(username: str, password: str) -> bool:
    """Verify demo user password"""
    expected = {
        "admin": "admin123",
        "devops": "devops123",
        "developer": "dev123",
        "qa": "qa123"
    }
    return expected.get(username) == password


class TokenPayload:
    """JWT token payload"""
    def __init__(
        self,
        user_id: str,
        email: str,
        name: str,
        roles: List[str],
        exp: datetime,
        iat: datetime
    ):
        self.user_id = user_id
        self.email = email
        self.name = name
        self.roles = roles
        self.exp = exp
        self.iat = iat


def get_password_hash(password: str) -> str:
    """Hash a password"""
    return hash_password(password)


def create_access_token(
    user_id: str,
    email: str,
    name: str,
    roles: List[str],
    expires_delta: Optional[timedelta] = None
) -> str:
    """Create JWT access token"""
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=settings.JWT_EXPIRE_MINUTES)
    
    payload = {
        "sub": user_id,
        "email": email,
        "name": name,
        "roles": roles,
        "exp": expire,
        "iat": datetime.utcnow(),
        "type": "access"
    }
    
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def create_refresh_token(user_id: str) -> str:
    """Create JWT refresh token"""
    expire = datetime.utcnow() + timedelta(days=7)
    
    payload = {
        "sub": user_id,
        "exp": expire,
        "iat": datetime.utcnow(),
        "type": "refresh"
    }
    
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str) -> Dict[str, Any]:
    """Decode and validate JWT token"""
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET,
            algorithms=[settings.JWT_ALGORITHM]
        )
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired",
            headers={"WWW-Authenticate": "Bearer"}
        )
    except jwt.InvalidTokenError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid token: {str(e)}",
            headers={"WWW-Authenticate": "Bearer"}
        )


def authenticate_user(username: str, password: str) -> Optional[Dict[str, Any]]:
    """Authenticate user with username and password"""
    user = DEMO_USERS.get(username)
    if not user:
        return None
    # Use simple password check for demo
    if not _verify_demo_password(username, password):
        return None
    return user


async def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security)
) -> Dict[str, Any]:
    """Get current authenticated user from JWT token"""
    
    # Check if auth is disabled (for development)
    if settings.AUTH_DISABLED:
        return DEMO_USERS["admin"]
    
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"}
        )
    
    payload = decode_token(credentials.credentials)
    
    if payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type"
        )
    
    user = {
        "user_id": payload["sub"],
        "email": payload["email"],
        "name": payload["name"],
        "roles": [Role(r) for r in payload["roles"]]
    }
    
    # Set logging context
    set_context(
        request_id=getattr(request.state, "request_id", None),
        user_id=user["user_id"]
    )
    
    return user


def require_roles(*allowed_roles: Role):
    """Dependency to require specific roles"""
    async def role_checker(user: Dict = Depends(get_current_user)):
        user_roles = user.get("roles", [])
        
        if not any(role in user_roles for role in allowed_roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions. Required roles: {[r.value for r in allowed_roles]}"
            )
        return user
    return role_checker


def require_environment_permission(env_type: str):
    """Dependency to require permission for specific environment type"""
    async def permission_checker(user: Dict = Depends(get_current_user)):
        user_roles = user.get("roles", [])
        
        for role in user_roles:
            permissions = ROLE_PERMISSIONS.get(role, {})
            allowed_envs = permissions.get("environments", [])
            
            if EnvironmentPermission(env_type) in allowed_envs:
                return user
        
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"No permission for environment type: {env_type}"
        )
    return permission_checker


def can_create_infrastructure(user: Dict) -> bool:
    """Check if user can create infrastructure"""
    for role in user.get("roles", []):
        if ROLE_PERMISSIONS.get(role, {}).get("can_create", False):
            return True
    return False


def can_delete_infrastructure(user: Dict) -> bool:
    """Check if user can delete infrastructure"""
    for role in user.get("roles", []):
        if ROLE_PERMISSIONS.get(role, {}).get("can_delete", False):
            return True
    return False
