"""
routes/jenkins.py — Jenkins CI integration endpoints.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from services.auth_service import get_current_user, require_super_admin
from services.jenkins_service import get_jenkins_service

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/jenkins",
    tags=["Jenkins"],
    dependencies=[Depends(get_current_user)],
)


# ── Request Models ─────────────────────────────────────────────────────────────


class JenkinsConnectRequest(BaseModel):
    base_url: str = Field(..., description="Jenkins base URL")
    username: str = Field(..., description="Jenkins username")
    api_token: str = Field(..., description="Jenkins API token")


class TriggerBuildRequest(BaseModel):
    job_name: str = Field(..., description="Jenkins job name")
    parameters: Optional[Dict[str, str]] = Field(
        default=None, description="Optional build parameters"
    )


# ── Endpoints ──────────────────────────────────────────────────────────────────


@router.post("/connect", summary="Connect to Jenkins", dependencies=[Depends(require_super_admin)])
async def connect(request: JenkinsConnectRequest) -> Dict[str, Any]:
    svc = get_jenkins_service()
    result = svc.connect(
        base_url=request.base_url,
        username=request.username,
        api_token=request.api_token,
    )
    if not result.get("success"):
        raise HTTPException(status_code=401, detail=result.get("error", "Connection failed"))
    return result


@router.post("/disconnect", summary="Disconnect from Jenkins", dependencies=[Depends(require_super_admin)])
async def disconnect() -> Dict[str, str]:
    svc = get_jenkins_service()
    svc.disconnect()
    return {"message": "Disconnected"}


@router.get("/status", summary="Get Jenkins connection status")
async def status() -> Dict[str, Any]:
    svc = get_jenkins_service()
    return {"connected": svc.is_connected()}


@router.get("/jobs", summary="List Jenkins jobs")
async def get_jobs() -> Dict[str, Any]:
    svc = get_jenkins_service()
    if not svc.is_connected():
        raise HTTPException(status_code=400, detail="Not connected to Jenkins")
    try:
        jobs = svc.get_jobs()
        return {"jobs": jobs, "count": len(jobs)}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/trigger", summary="Trigger a Jenkins build")
async def trigger_build(
    request: TriggerBuildRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    svc = get_jenkins_service()
    if not svc.is_connected():
        raise HTTPException(status_code=400, detail="Not connected to Jenkins")
    try:
        result = svc.trigger_build(
            job_name=request.job_name,
            parameters=request.parameters,
        )
        if not result.get("success"):
            raise HTTPException(status_code=500, detail=result.get("error"))
        try:
            from services.stats_service import get_stats_service
            get_stats_service().record_usage(
                tokens=0,
                username=current_user["username"],
                is_jenkins=True,
                is_passed=result.get("success")
            )
        except Exception as stats_exc:
            logger.error("Failed to record jenkins build stats: %s", stats_exc)
        return result
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/jobs/{job_name}/builds/{build_number}/status", summary="Get build status")
async def get_build_status(job_name: str, build_number: int) -> Dict[str, Any]:
    svc = get_jenkins_service()
    if not svc.is_connected():
        raise HTTPException(status_code=400, detail="Not connected to Jenkins")
    try:
        return svc.get_build_status(job_name=job_name, build_number=build_number)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get(
    "/jobs/{job_name}/builds/{build_number}/log",
    summary="Stream console log (SSE)",
)
async def stream_console_log(job_name: str, build_number: int, start: int = 0):
    svc = get_jenkins_service()
    if not svc.is_connected():
        raise HTTPException(status_code=400, detail="Not connected to Jenkins")

    async def event_generator():
        try:
            for chunk in svc.stream_console_log(
                job_name=job_name, build_number=build_number, start=start
            ):
                yield chunk
        except Exception as exc:
            yield f"data: {json.dumps({'type': 'error', 'message': str(exc)})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
