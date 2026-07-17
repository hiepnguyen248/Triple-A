"""
routes/generator.py — Robot Framework script generation endpoints.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field

from config import get_settings
from services.auth_service import ROLE_MEMBER, get_current_user, require_admin
from services.generator_service import get_generator_service

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/generator",
    tags=["Generator"],
    dependencies=[Depends(get_current_user)],
)


# ── Request Models ─────────────────────────────────────────────────────────────


class GenerateRequest(BaseModel):
    test_items: List[Dict[str, Any]] = Field(..., description="List of test case objects")
    suite_name: str = Field(default="Generated Test Suite", description="Robot suite name")
    model: str = Field(default="qwen3.5:4b", description="Ollama model to use")
    top_k_keywords: int = Field(default=20, ge=1, le=50)
    oem: Optional[str] = Field(default=None, description="Target OEM (e.g. VinFast, Toyota)")
    project_type: Optional[str] = Field(default=None, description="Target Project Type (e.g. AVN, Telematics, Cluster)")
    run_dryrun: bool = Field(default=False, description="Run robot --dryrun after generation when available")


class SaveScriptRequest(BaseModel):
    content: str = Field(..., description=".robot file content")
    script_name: str = Field(..., description="Filename (with or without .robot extension)")
    output_dir: Optional[str] = Field(default=None, description="Override output directory")


class ValidateScriptRequest(BaseModel):
    content: str = Field(..., description=".robot file content to validate")
    expected_test_count: int = Field(default=0, ge=0)
    run_dryrun: bool = Field(default=False)


class BrowseRequest(BaseModel):
    path: str = Field(default=".", description="Server directory path to browse")


def _script_root() -> Path:
    settings = get_settings()
    root = Path(settings.robot_scripts_dir).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def _resolve_script_dir(path: Optional[str]) -> Path:
    root = _script_root()
    if not path:
        return root
    target = Path(path).resolve()
    try:
        target.relative_to(root)
    except ValueError as exc:
        raise HTTPException(status_code=403, detail="Path must be inside robot scripts directory") from exc
    return target


# ── Endpoints ──────────────────────────────────────────────────────────────────


@router.post("/generate", summary="Generate Robot Framework script (SSE stream)")
async def generate_script(
    request: GenerateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
):
    """
    Phase 1: Search keyword library via RAG.
    Phase 2: LLM generates .robot script.
    Streams SSE events with tokens.
    """
    settings = get_settings()
    svc = get_generator_service()

    async def event_generator():
        usage_tracker = {"tokens": 0}
        try:
            for chunk in svc.generate_stream(
                test_items=request.test_items,
                suite_name=request.suite_name,
                ollama_base_url=settings.ollama_base_url,
                model=request.model,
                top_k_keywords=request.top_k_keywords,
                oem=request.oem,
                project_type=request.project_type,
                run_dryrun=request.run_dryrun,
                usage=usage_tracker,
            ):
                yield chunk
            
            # Record statistics
            try:
                from services.stats_service import get_stats_service
                tokens_count = usage_tracker.get("tokens", 0)
                if tokens_count <= 0:
                    tokens_count = len(request.test_items) * 350 + 1500
                get_stats_service().record_usage(
                    tokens=tokens_count,
                    username=current_user["username"],
                    is_script=True,
                    is_passed=request.run_dryrun,
                    model=request.model
                )
            except Exception as stats_exc:
                logger.error("Failed to record stats: %s", stats_exc)
        except Exception as exc:
            logger.error("Generation stream error: %s", exc)
            yield f"data: {json.dumps({'type': 'error', 'message': str(exc)})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/validate", summary="Validate Robot Framework script quality")
async def validate_script(
    request: ValidateScriptRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    svc = get_generator_service()
    result = svc.validate_script(
        content=request.content,
        expected_test_count=request.expected_test_count,
        run_dryrun=request.run_dryrun,
    )
    if result.get("success"):
        try:
            from services.stats_service import get_stats_service
            get_stats_service().record_usage(
                tokens=0,
                username=current_user["username"],
                is_reviewed=True
            )
        except Exception as stats_exc:
            logger.error("Failed to record validate stats: %s", stats_exc)
    return result


@router.post("/save", summary="Save generated .robot script")
async def save_script(
    request: SaveScriptRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    if current_user.get("role") == ROLE_MEMBER and request.output_dir:
        raise HTTPException(status_code=403, detail="Members cannot override the output folder")
    svc = get_generator_service()
    output_dir = _resolve_script_dir(request.output_dir)
    try:
        result = svc.save_script(
            content=request.content,
            script_name=request.script_name,
            output_dir=str(output_dir),
        )
        return {"success": True, **result}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/scripts", summary="List saved .robot scripts")
async def list_scripts(scripts_dir: Optional[str] = None) -> Dict[str, Any]:
    svc = get_generator_service()
    target_dir = _resolve_script_dir(scripts_dir)
    scripts = svc.list_scripts(str(target_dir))
    return {"scripts": scripts, "count": len(scripts), "directory": str(target_dir)}


@router.get("/download/{script_name:path}", summary="Download a .robot script")
async def download_script(script_name: str, scripts_dir: Optional[str] = None):
    base_dir = _resolve_script_dir(scripts_dir)
    target = (base_dir / script_name).resolve()

    # Security check
    try:
        target.relative_to(base_dir)
    except ValueError:
        raise HTTPException(status_code=403, detail="Access denied")

    if not target.exists():
        raise HTTPException(status_code=404, detail="Script not found")

    return FileResponse(
        path=str(target),
        filename=target.name,
        media_type="text/plain",
    )


@router.post("/browse", summary="Browse server directory for folder selection", dependencies=[Depends(require_admin)])
async def browse_directory(request: BrowseRequest) -> Dict[str, Any]:
    svc = get_generator_service()
    target = _resolve_script_dir(None if request.path in ("", ".") else request.path)
    return svc.browse_directory(str(target))
