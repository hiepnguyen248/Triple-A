"""
routes/auth.py — Authentication endpoints.
"""

from __future__ import annotations

import logging
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, Field

from services.auth_service import get_auth_service, get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/auth", tags=["Auth"])


class UserRegister(BaseModel):
    username: str = Field(..., min_length=3, max_length=50, description="Unique username")
    password: str = Field(..., min_length=6, max_length=100, description="Raw password")


class UserOut(BaseModel):
    id: str
    username: str
    role: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str
    user: UserOut


@router.post("/register", response_model=UserOut, summary="Register a new user")
async def register(data: UserRegister) -> Any:
    auth_service = get_auth_service()
    
    # Check if user already exists
    existing = auth_service.get_user(data.username)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already registered"
        )
        
    user = auth_service.create_user(data.username, data.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to register user"
        )
    return UserOut(id=user["id"], username=user["username"], role=user["role"])


@router.post("/login", response_model=TokenOut, summary="Authenticate and get JWT token")
async def login(form_data: OAuth2PasswordRequestForm = Depends()) -> Any:
    auth_service = get_auth_service()
    
    user = auth_service.get_user(form_data.username)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
        
    if not auth_service.verify_password(form_data.password, user["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
        
    # Create JWT
    token_data = {"sub": user["username"], "uid": user["id"], "role": user["role"]}
    access_token = auth_service.create_access_token(data=token_data)
    
    user_out = UserOut(id=user["id"], username=user["username"], role=user["role"])
    return TokenOut(access_token=access_token, token_type="bearer", user=user_out)


@router.get("/me", response_model=UserOut, summary="Get details of currently logged-in user")
async def get_me(current_user: dict[str, Any] = Depends(get_current_user)) -> Any:
    return UserOut(
        id=current_user["id"],
        username=current_user["username"],
        role=current_user["role"]
    )
