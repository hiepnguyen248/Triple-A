"""
services/auth_service.py — Service for user registration, login, and JWT validation.
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional
import os
import json

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

from config import get_settings
from services.db_service import get_db_service

logger = logging.getLogger(__name__)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

ROLE_SUPER_ADMIN = "super_admin"
ROLE_ADMIN = "admin"
ROLE_MEMBER = "member"
VALID_ROLES = {ROLE_SUPER_ADMIN, ROLE_ADMIN, ROLE_MEMBER}

class AuthService:
    _instance: AuthService | None = None

    def __new__(cls) -> "AuthService":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._fallback_users_file = "./data/local_db/users.json"
            os.makedirs("./data/local_db", exist_ok=True)
        return cls._instance

    # ── Password Hashing ──────────────────────────────────────────────────────

    def hash_password(self, password: str) -> str:
        """Hash a password using bcrypt."""
        salt = bcrypt.gensalt()
        hashed = bcrypt.hashpw(password.encode("utf-8"), salt)
        return hashed.decode("utf-8")

    def verify_password(self, password: str, hashed_password: str) -> bool:
        """Verify a password against a bcrypt hash."""
        try:
            return bcrypt.checkpw(password.encode("utf-8"), hashed_password.encode("utf-8"))
        except Exception as exc:
            logger.error("Password verification failed: %s", exc)
            return False

    # ── JWT Operations ────────────────────────────────────────────────────────

    def create_access_token(self, data: dict, expires_delta: Optional[timedelta] = None) -> str:
        """Generate a JWT access token."""
        to_encode = data.copy()
        settings = get_settings()
        if expires_delta:
            expire = datetime.now(timezone.utc) + expires_delta
        else:
            expire = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_expiration_minutes)
        to_encode.update({"exp": expire})
        encoded_jwt = jwt.encode(to_encode, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
        return encoded_jwt

    def decode_access_token(self, token: str) -> Optional[dict]:
        """Decode a JWT access token."""
        settings = get_settings()
        try:
            payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
            return payload
        except jwt.PyJWTError as exc:
            logger.warning("JWT token decoding failed: %s", exc)
            return None

    # ── User CRUD (with MongoDB & local fallback) ──────────────────────────────

    def get_user(self, username: str) -> Optional[Dict[str, Any]]:
        """Retrieve user details by username."""
        db = get_db_service()
        if db.is_configured():
            try:
                user = db._col("users").find_one({"username": username})
                if user:
                    user["id"] = str(user["_id"])
                    return self._normalize_user(user)
            except Exception as exc:
                logger.error("MongoDB get_user failed, falling back: %s", exc)

        # Fallback to local JSON
        user = self._get_fallback_user(username)
        return self._normalize_user(user) if user else None

    def get_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve user details by id."""
        db = get_db_service()
        if db.is_configured():
            try:
                from bson import ObjectId
                user = db._col("users").find_one({"_id": ObjectId(user_id)})
                if user:
                    user["id"] = str(user["_id"])
                    return self._normalize_user(user)
            except Exception as exc:
                logger.error("MongoDB get_user_by_id failed, falling back: %s", exc)

        # Fallback to local JSON
        user = self._get_fallback_user_by_id(user_id)
        return self._normalize_user(user) if user else None

    def create_user(self, username: str, password_raw: str, role: str = ROLE_MEMBER) -> Optional[Dict[str, Any]]:
        """Create and save a new user profile."""
        role = self._effective_role(username, role)
        hashed_password = self.hash_password(password_raw)
        created_at = datetime.now(timezone.utc)
        
        db = get_db_service()
        if db.is_configured():
            try:
                # Check for existing user first
                existing = db._col("users").find_one({"username": username})
                if existing:
                    return None
                doc = {
                    "username": username,
                    "hashed_password": hashed_password,
                    "role": role,
                    "created_at": created_at
                }
                result = db._col("users").insert_one(doc)
                doc["id"] = str(result.inserted_id)
                return doc
            except Exception as exc:
                logger.error("MongoDB create_user failed, falling back: %s", exc)

        # Fallback to local JSON
        return self._create_fallback_user(username, hashed_password, role, created_at)

    def list_users(self) -> list[Dict[str, Any]]:
        """Return user profiles without password hashes."""
        db = get_db_service()
        if db.is_configured():
            try:
                users = []
                for user in db._col("users").find({}, {"hashed_password": 0}):
                    user["id"] = str(user.pop("_id"))
                    users.append(self._public_user(self._normalize_user(user)))
                return sorted(users, key=lambda item: item["username"].lower())
            except Exception as exc:
                logger.error("MongoDB list_users failed, falling back: %s", exc)

        users = [self._public_user(self._normalize_user(user)) for user in self._load_fallback_users().values()]
        return sorted(users, key=lambda item: item["username"].lower())

    def update_user_role(self, user_id: str, role: str) -> Optional[Dict[str, Any]]:
        """Promote or demote a non-super-admin user."""
        if role not in {ROLE_ADMIN, ROLE_MEMBER}:
            raise ValueError("Role must be admin or member")

        target = self.get_user_by_id(user_id)
        if target is None:
            return None
        if self._effective_role(target["username"], target.get("role")) == ROLE_SUPER_ADMIN:
            raise ValueError("The super admin role cannot be changed")

        db = get_db_service()
        if db.is_configured():
            try:
                from bson import ObjectId
                result = db._col("users").update_one({"_id": ObjectId(user_id)}, {"$set": {"role": role}})
                if result.matched_count:
                    return self._public_user(self.get_user_by_id(user_id))
            except Exception as exc:
                logger.error("MongoDB update_user_role failed, falling back: %s", exc)

        users = self._load_fallback_users()
        if user_id not in users:
            return None
        users[user_id]["role"] = role
        self._save_fallback_users(users)
        return self._public_user(self._normalize_user(users[user_id]))

    def _effective_role(self, username: str, role: Optional[str]) -> str:
        settings = get_settings()
        if username.casefold() == settings.super_admin_username.casefold():
            return ROLE_SUPER_ADMIN
        return role if role in {ROLE_ADMIN, ROLE_MEMBER} else ROLE_MEMBER

    def _normalize_user(self, user: Dict[str, Any]) -> Dict[str, Any]:
        normalized = dict(user)
        normalized["role"] = self._effective_role(str(normalized.get("username", "")), normalized.get("role"))
        return normalized

    @staticmethod
    def _public_user(user: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "id": str(user["id"]),
            "username": str(user["username"]),
            "role": str(user["role"]),
            "created_at": str(user.get("created_at", "")),
        }

    # ── Local File System fallbacks for users ──────────────────────────────────

    def _load_fallback_users(self) -> dict[str, dict[str, Any]]:
        if not os.path.exists(self._fallback_users_file):
            return {}
        try:
            with open(self._fallback_users_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as exc:
            logger.error("Failed to load local users JSON: %s", exc)
            return {}

    def _save_fallback_users(self, users: dict[str, dict[str, Any]]) -> None:
        try:
            with open(self._fallback_users_file, "w", encoding="utf-8") as f:
                json.dump(users, f, indent=2, default=str)
        except Exception as exc:
            logger.error("Failed to save local users JSON: %s", exc)

    def _get_fallback_user(self, username: str) -> Optional[Dict[str, Any]]:
        users = self._load_fallback_users()
        for u in users.values():
            if u.get("username") == username:
                return u
        return None

    def _get_fallback_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        users = self._load_fallback_users()
        return users.get(user_id)

    def _create_fallback_user(self, username: str, hashed_pw: str, role: str, created_at: datetime) -> Optional[Dict[str, Any]]:
        users = self._load_fallback_users()
        # Check duplicate
        for u in users.values():
            if u.get("username") == username:
                return None
        
        user_id = f"local_u_{uuid.uuid4().hex}"
        doc = {
            "id": user_id,
            "username": username,
            "hashed_password": hashed_pw,
            "role": role,
            "created_at": created_at.isoformat()
        }
        users[user_id] = doc
        self._save_fallback_users(users)
        return doc


_auth_service: AuthService | None = None

def get_auth_service() -> AuthService:
    global _auth_service
    if _auth_service is None:
        _auth_service = AuthService()
    return _auth_service


# ── Dependency for FastAPI routes ──────────────────────────────────────────

async def get_current_user(token: str = Depends(oauth2_scheme)) -> dict[str, Any]:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    auth_service = get_auth_service()
    payload = auth_service.decode_access_token(token)
    if payload is None:
        raise credentials_exception
    username: str = payload.get("sub")
    user_id: str = payload.get("uid")
    if username is None or user_id is None:
        raise credentials_exception
        
    user = auth_service.get_user_by_id(user_id)
    if user is None:
        raise credentials_exception
    return user


async def require_super_admin(current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    if current_user.get("role") != ROLE_SUPER_ADMIN:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Super admin access required")
    return current_user


async def require_admin(current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    if current_user.get("role") not in {ROLE_SUPER_ADMIN, ROLE_ADMIN}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")
    return current_user
