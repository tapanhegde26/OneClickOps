"""
SSM Platform - Authentication Endpoints
JWT authentication API

Author: Platform Engineering Team
Date: 2024
"""

from datetime import timedelta
from fastapi import APIRouter, HTTPException, status, Depends

from app.models.requests import LoginRequest, RefreshTokenRequest
from app.models.responses import TokenResponse, UserResponse, ErrorResponse
from app.services.auth import (
    authenticate_user,
    create_access_token,
    create_refresh_token,
    decode_token,
    get_current_user,
    DEMO_USERS
)
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

router = APIRouter()


@router.post(
    "/login",
    response_model=TokenResponse,
    responses={
        401: {"model": ErrorResponse, "description": "Invalid credentials"}
    },
    summary="User Login",
    description="Authenticate with username and password to receive JWT tokens"
)
async def login(request: LoginRequest):
    """
    Authenticate user and return JWT tokens.
    
    Demo users:
    - admin / admin123 (full access)
    - devops / devops123 (dev, qa, stage, uat)
    - developer / dev123 (dev only)
    - qa / qa123 (dev, qa)
    """
    user = authenticate_user(request.username, request.password)
    
    if not user:
        logger.warning(f"Failed login attempt for user: {request.username}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Bearer"}
        )
    
    # Create tokens
    access_token = create_access_token(
        user_id=user["user_id"],
        email=user["email"],
        name=user["name"],
        roles=[r.value for r in user["roles"]],
        expires_delta=timedelta(minutes=settings.JWT_EXPIRE_MINUTES)
    )
    
    refresh_token = create_refresh_token(user["user_id"])
    
    logger.info(f"User logged in: {user['email']}")
    
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        expires_in=settings.JWT_EXPIRE_MINUTES * 60,
        user=UserResponse(
            user_id=user["user_id"],
            email=user["email"],
            name=user["name"],
            roles=[r.value for r in user["roles"]]
        )
    )


@router.post(
    "/refresh",
    response_model=TokenResponse,
    responses={
        401: {"model": ErrorResponse, "description": "Invalid refresh token"}
    },
    summary="Refresh Token",
    description="Get new access token using refresh token"
)
async def refresh_token(request: RefreshTokenRequest):
    """Refresh access token using refresh token"""
    
    try:
        payload = decode_token(request.refresh_token)
        
        if payload.get("type") != "refresh":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token type"
            )
        
        user_id = payload["sub"]
        
        # Find user (in production, query database)
        user = None
        for u in DEMO_USERS.values():
            if u["user_id"] == user_id:
                user = u
                break
        
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found"
            )
        
        # Create new access token
        access_token = create_access_token(
            user_id=user["user_id"],
            email=user["email"],
            name=user["name"],
            roles=[r.value for r in user["roles"]]
        )
        
        return TokenResponse(
            access_token=access_token,
            token_type="bearer",
            expires_in=settings.JWT_EXPIRE_MINUTES * 60
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Token refresh failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token"
        )


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get Current User",
    description="Get information about the currently authenticated user"
)
async def get_me(current_user: dict = Depends(get_current_user)):
    """Get current user information"""
    return UserResponse(
        user_id=current_user["user_id"],
        email=current_user["email"],
        name=current_user["name"],
        roles=[r.value for r in current_user["roles"]]
    )


@router.post(
    "/logout",
    summary="Logout",
    description="Logout current user (client should discard tokens)"
)
async def logout(current_user: dict = Depends(get_current_user)):
    """
    Logout user.
    
    Note: JWT tokens are stateless, so this endpoint just confirms logout.
    The client should discard the tokens. For production, implement token
    blacklisting using Redis.
    """
    logger.info(f"User logged out: {current_user['email']}")
    return {"message": "Successfully logged out"}
