"""
routes/codebeamer.py — Codebeamer ALM REST API endpoints.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from services.auth_service import get_current_user, require_super_admin
from services.codebeamer_service import get_codebeamer_service

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/codebeamer",
    tags=["Codebeamer"],
    dependencies=[Depends(get_current_user)],
)


# ── Request Models ─────────────────────────────────────────────────────────────


class ConnectRequest(BaseModel):
    base_url: str = Field(..., description="Codebeamer base URL")
    username: str = Field(..., description="Codebeamer username")
    password: str = Field(..., description="Codebeamer password")


class FetchItemsRequest(BaseModel):
    item_ids: List[int] = Field(..., description="List of Codebeamer item IDs to fetch")


# ── Endpoints ──────────────────────────────────────────────────────────────────


@router.post("/connect", summary="Connect to Codebeamer", dependencies=[Depends(require_super_admin)])
async def connect(request: ConnectRequest) -> Dict[str, Any]:
    """Test connection and store credentials."""
    svc = get_codebeamer_service()
    result = svc.connect(
        base_url=request.base_url,
        username=request.username,
        password=request.password,
    )
    if not result.get("success"):
        raise HTTPException(status_code=401, detail=result.get("error", "Connection failed"))
    return result


@router.post("/disconnect", summary="Disconnect from Codebeamer", dependencies=[Depends(require_super_admin)])
async def disconnect() -> Dict[str, str]:
    svc = get_codebeamer_service()
    svc.disconnect()
    return {"message": "Disconnected"}


@router.get("/status", summary="Get connection status")
async def status() -> Dict[str, Any]:
    svc = get_codebeamer_service()
    return {"connected": svc.is_connected()}


@router.get("/projects", summary="List Codebeamer projects")
async def get_projects(page: int = 1, page_size: int = 50) -> Dict[str, Any]:
    svc = get_codebeamer_service()
    if not svc.is_connected():
        raise HTTPException(status_code=400, detail="Not connected to Codebeamer")
    try:
        return svc.get_projects(page=page, page_size=page_size)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/projects/{project_id}/trackers", summary="List trackers for a project")
async def get_trackers(project_id: int) -> Dict[str, Any]:
    svc = get_codebeamer_service()
    if not svc.is_connected():
        raise HTTPException(status_code=400, detail="Not connected to Codebeamer")
    try:
        return svc.get_trackers(project_id=project_id)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/trackers/{tracker_id}/items", summary="List items in a tracker")
async def get_tracker_items(
    tracker_id: int,
    page: int = 1,
    page_size: int = 50,
) -> Dict[str, Any]:
    svc = get_codebeamer_service()
    if not svc.is_connected():
        raise HTTPException(status_code=400, detail="Not connected to Codebeamer")
    try:
        return svc.get_tracker_items(tracker_id=tracker_id, page=page, page_size=page_size)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/items/{item_id}", summary="Get full detail of a test item")
async def get_item(item_id: int) -> Dict[str, Any]:
    svc = get_codebeamer_service()
    if not svc.is_connected():
        raise HTTPException(status_code=400, detail="Not connected to Codebeamer")
    try:
        return svc.get_item_detail(item_id=item_id)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/items/fetch", summary="Fetch multiple test items by ID")
async def fetch_items(request: FetchItemsRequest) -> Dict[str, Any]:
    svc = get_codebeamer_service()
    if not svc.is_connected():
        raise HTTPException(status_code=400, detail="Not connected to Codebeamer")
    try:
        items = svc.get_items_batch(item_ids=request.item_ids)
        return {"items": items, "count": len(items)}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/items/{item_id}/raw", summary="[DEBUG] Get raw JSON of a test item (no parsing)")
async def get_item_raw(item_id: int) -> Dict[str, Any]:
    """
    Returns the raw Codebeamer JSON response for a single item WITHOUT any parsing.
    Also includes a _debug summary showing:
      - All top-level JSON keys
      - All customField names found
      - Whether a native testSteps array exists
      - A 2-item sample of testSteps (if present)

    Use this endpoint to inspect the actual JSON structure before customising the parser.
    """
    svc = get_codebeamer_service()
    if not svc.is_connected():
        raise HTTPException(status_code=400, detail="Not connected to Codebeamer")
    try:
        return svc.get_item_raw(item_id=item_id)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
