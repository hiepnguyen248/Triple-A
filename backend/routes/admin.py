"""Role management and administrator-only runtime configuration."""

from __future__ import annotations

import time
from typing import Any, Dict, Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from config import get_settings
from services.auth_service import (
    get_auth_service,
    require_admin,
    require_super_admin,
    get_current_user,
)
from services.runtime_config_service import get_runtime_config_service

router = APIRouter(prefix="/api/admin", tags=["Administration"])


class RoleUpdate(BaseModel):
    role: str = Field(..., pattern="^(admin|member)$")


class RuntimeConfigUpdate(BaseModel):
    llm_provider: Optional[str] = None
    ollama_base_url: Optional[str] = None
    ollama_model: Optional[str] = None
    ollama_embedding_model: Optional[str] = None
    exacode_api_key: Optional[str] = None
    exacode_base_url: Optional[str] = None
    exacode_model: Optional[str] = None
    exa_code_base_url: Optional[str] = None
    exa_api_key: Optional[str] = None


@router.get("/users", dependencies=[Depends(require_super_admin)])
async def list_users() -> Dict[str, Any]:
    users = get_auth_service().list_users()
    return {"users": users, "count": len(users)}


@router.patch("/users/{user_id}/role", dependencies=[Depends(require_super_admin)])
async def update_user_role(user_id: str, request: RoleUpdate) -> Dict[str, Any]:
    try:
        user = get_auth_service().update_user_role(user_id, request.role)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return {"user": user}


@router.get("/runtime-config")
async def get_runtime_config(_: dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    return get_runtime_config_service().get_public()


@router.patch("/runtime-config")
async def update_runtime_config(
    request: RuntimeConfigUpdate,
    _: dict[str, Any] = Depends(require_admin),
) -> Dict[str, Any]:
    try:
        return get_runtime_config_service().update(request.model_dump(exclude_unset=True))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/ollama/check")
async def check_ollama(_: dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    settings = get_settings()
    started = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(f"{settings.ollama_base_url.rstrip('/')}/api/tags")
            response.raise_for_status()
            payload = response.json()
        return {
            "connected": True,
            "latency_ms": round((time.perf_counter() - started) * 1000),
            "models": [item.get("name") for item in payload.get("models", []) if item.get("name")],
        }
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Ollama connection failed: {exc}") from exc


@router.post("/exa-code/check")
async def check_exa_code(_: dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    settings = get_settings()
    if not settings.exa_api_key:
        raise HTTPException(status_code=400, detail="Exa Code API key is not configured")

    started = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.post(
                f"{settings.exa_code_base_url.rstrip('/')}/context",
                headers={"x-api-key": settings.exa_api_key, "Content-Type": "application/json"},
                json={"query": "Robot Framework BuiltIn library", "tokensNum": 50},
            )
            response.raise_for_status()
            payload = response.json()
        return {
            "connected": True,
            "latency_ms": round((time.perf_counter() - started) * 1000),
            "results_count": payload.get("resultsCount", 0),
        }
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Exa Code connection failed: {exc}") from exc


@router.post("/exacode/check")
async def check_exacode(_: dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    settings = get_settings()
    started = time.perf_counter()
    try:
        from langchain_openai import ChatOpenAI
        from langchain_core.messages import HumanMessage
        llm = ChatOpenAI(
            openai_api_base=settings.exacode_base_url,
            openai_api_key=settings.exacode_api_key or "noop",
            model_name=settings.exacode_model,
            max_tokens=5,
            timeout=10.0,
        )
        response = await llm.ainvoke([HumanMessage(content="ping")])
        return {
            "connected": True,
            "latency_ms": round((time.perf_counter() - started) * 1000),
            "response": response.content,
        }
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"LGE EXACODE connection failed: {exc}") from exc


@router.get("/dashboard-stats")
async def get_dashboard_stats(_: dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    from services.stats_service import get_stats_service
    return get_stats_service().get_stats()


