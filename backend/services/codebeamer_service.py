"""
services/codebeamer_service.py — Codebeamer REST API client.

Handles Basic Auth connection, project listing, tracker listing,
and test item fetching from a Codebeamer ALM instance.

Supports multiple Codebeamer JSON structures:
  - Native testSteps array (v3 API: [{action, expectedResult, description}])
  - customFields with 'step'/'action'/'precondition' field names (text or list)
  - HTML description field (auto-stripped to plain text)
"""

from __future__ import annotations

import base64
import logging
import re
from typing import Any, Dict, List, Optional

import httpx

logger = logging.getLogger(__name__)


def _strip_html(text: str) -> str:
    """Remove HTML tags from a string and normalise whitespace."""
    if not text:
        return ""
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


class CodebeamerService:
    """
    Singleton service for communicating with a Codebeamer REST API.

    Credentials are stored in memory per session after a successful connect.
    """

    _instance: CodebeamerService | None = None

    def __new__(cls) -> "CodebeamerService":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._base_url = None
            cls._instance._auth_header = None
            cls._instance._connected = False
        return cls._instance

    # ── Connection ────────────────────────────────────────────────────────────

    def connect(self, base_url: str, username: str, password: str) -> Dict[str, Any]:
        """
        Test connection to Codebeamer and store credentials.

        Args:
            base_url: Codebeamer base URL (e.g. https://cb.example.com)
            username: Codebeamer username
            password: Codebeamer password

        Returns:
            Dict with success status and user info if successful.
        """
        base_url = base_url.rstrip("/")
        credentials = base64.b64encode(f"{username}:{password}".encode()).decode()
        auth_header = f"Basic {credentials}"

        try:
            with httpx.Client(timeout=15.0, verify=False) as client:
                # Test with /api/v3/users/me endpoint
                response = client.get(
                    f"{base_url}/api/v3/users/me",
                    headers={
                        "Authorization": auth_header,
                        "Accept": "application/json",
                    },
                )
                if response.status_code == 200:
                    user_data = response.json()
                    self._base_url = base_url
                    self._auth_header = auth_header
                    self._connected = True
                    logger.info("Connected to Codebeamer: %s as %s", base_url, username)
                    return {
                        "success": True,
                        "user": {
                            "id": user_data.get("id"),
                            "name": user_data.get("name", username),
                            "email": user_data.get("email", ""),
                        },
                        "base_url": base_url,
                    }
                else:
                    logger.warning(
                        "Codebeamer auth failed: %d %s", response.status_code, response.text[:200]
                    )
                    return {
                        "success": False,
                        "error": f"Authentication failed: HTTP {response.status_code}",
                    }
        except httpx.ConnectError as e:
            return {"success": False, "error": f"Connection refused: {base_url}"}
        except Exception as exc:
            logger.error("Codebeamer connect error: %s", exc)
            return {"success": False, "error": str(exc)}

    def is_connected(self) -> bool:
        return self._connected

    def disconnect(self) -> None:
        self._base_url = None
        self._auth_header = None
        self._connected = False

    # ── Projects ──────────────────────────────────────────────────────────────

    def get_projects(self, page: int = 1, page_size: int = 50) -> Dict[str, Any]:
        """Fetch list of Codebeamer projects."""
        self._ensure_connected()
        try:
            with httpx.Client(timeout=20.0, verify=False) as client:
                response = client.get(
                    f"{self._base_url}/api/v3/projects",
                    headers=self._headers(),
                    params={"page": page, "pageSize": page_size},
                )
                response.raise_for_status()
                data = response.json()
                # Codebeamer v3 API returns {total, page, pageSize, projects}
                projects = data.get("projects", data if isinstance(data, list) else [])
                return {
                    "total": data.get("total", len(projects)),
                    "projects": [
                        {
                            "id": p.get("id"),
                            "name": p.get("name", "Unknown"),
                            "description": p.get("description", ""),
                            "keyName": p.get("keyName", ""),
                        }
                        for p in projects
                    ],
                }
        except Exception as exc:
            logger.error("Failed to get projects: %s", exc)
            raise

    # ── Trackers ──────────────────────────────────────────────────────────────

    def get_trackers(self, project_id: int) -> Dict[str, Any]:
        """Fetch trackers (including Test Run trackers) for a project."""
        self._ensure_connected()
        try:
            with httpx.Client(timeout=20.0, verify=False) as client:
                response = client.get(
                    f"{self._base_url}/api/v3/projects/{project_id}/trackers",
                    headers=self._headers(),
                )
                response.raise_for_status()
                data = response.json()
                trackers = data if isinstance(data, list) else data.get("trackers", [])
                return {
                    "trackers": [
                        {
                            "id": t.get("id"),
                            "name": t.get("name", "Unknown"),
                            "type": t.get("type", {}).get("name", "") if isinstance(t.get("type"), dict) else str(t.get("type", "")),
                            "keyName": t.get("keyName", ""),
                        }
                        for t in trackers
                    ]
                }
        except Exception as exc:
            logger.error("Failed to get trackers for project %d: %s", project_id, exc)
            raise

    # ── Test Items ────────────────────────────────────────────────────────────

    def get_tracker_items(
        self,
        tracker_id: int,
        page: int = 1,
        page_size: int = 50,
    ) -> Dict[str, Any]:
        """Fetch test items from a tracker."""
        self._ensure_connected()
        try:
            with httpx.Client(timeout=30.0, verify=False) as client:
                response = client.get(
                    f"{self._base_url}/api/v3/trackers/{tracker_id}/items",
                    headers=self._headers(),
                    params={"page": page, "pageSize": page_size},
                )
                response.raise_for_status()
                data = response.json()
                items_raw = data.get("itemRefs", data.get("items", data if isinstance(data, list) else []))
                items = [self._parse_item_summary(i) for i in items_raw]
                return {
                    "total": data.get("total", len(items)),
                    "page": page,
                    "items": items,
                }
        except Exception as exc:
            logger.error("Failed to get items for tracker %d: %s", tracker_id, exc)
            raise

    def get_item_detail(self, item_id: int) -> Dict[str, Any]:
        """Fetch full detail of a single test item."""
        self._ensure_connected()
        try:
            with httpx.Client(timeout=20.0, verify=False) as client:
                response = client.get(
                    f"{self._base_url}/api/v3/items/{item_id}",
                    headers=self._headers(),
                )
                response.raise_for_status()
                return self._parse_item_detail(response.json())
        except Exception as exc:
            logger.error("Failed to get item %d: %s", item_id, exc)
            raise

    def get_item_raw(self, item_id: int) -> Dict[str, Any]:
        """
        Fetch RAW JSON of a single test item WITHOUT parsing.
        Used for debugging the actual Codebeamer response structure.
        Returns the full JSON response + a summary of top-level keys and
        all customField names found.
        """
        self._ensure_connected()
        try:
            with httpx.Client(timeout=20.0, verify=False) as client:
                response = client.get(
                    f"{self._base_url}/api/v3/items/{item_id}",
                    headers=self._headers(),
                )
                response.raise_for_status()
                raw = response.json()
                # Build a diagnostic summary
                top_keys = list(raw.keys()) if isinstance(raw, dict) else []
                custom_field_names = [
                    f.get("name", f"field_{i}")
                    for i, f in enumerate(raw.get("customFields", []))
                    if isinstance(f, dict)
                ]
                has_test_steps = "testSteps" in raw
                test_steps_sample = raw.get("testSteps", [])[:2] if has_test_steps else []
                return {
                    "item_id": item_id,
                    "raw": raw,
                    "_debug": {
                        "top_level_keys": top_keys,
                        "custom_field_names": custom_field_names,
                        "has_native_testSteps": has_test_steps,
                        "testSteps_sample": test_steps_sample,
                    },
                }
        except Exception as exc:
            logger.error("Failed to get raw item %d: %s", item_id, exc)
            raise

    def get_items_batch(self, item_ids: List[int]) -> List[Dict[str, Any]]:
        """Fetch full details for multiple test items."""
        results = []
        for item_id in item_ids:
            try:
                results.append(self.get_item_detail(item_id))
            except Exception as exc:
                logger.warning("Skipping item %d due to error: %s", item_id, exc)
                results.append({"id": item_id, "error": str(exc)})
        return results

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": self._auth_header,
            "Accept": "application/json",
            "Content-Type": "application/json",
        }

    def _ensure_connected(self) -> None:
        if not self._connected or not self._base_url:
            raise RuntimeError("Not connected to Codebeamer. Call connect() first.")

    def _parse_item_summary(self, raw: Dict[str, Any]) -> Dict[str, Any]:
        """Parse a lightweight item reference from tracker listing."""
        return {
            "id": raw.get("id"),
            "name": raw.get("name", f"Item {raw.get('id')}"),
            "summary": raw.get("summary", ""),
            "status": raw.get("status", {}).get("name", "") if isinstance(raw.get("status"), dict) else str(raw.get("status", "")),
        }

    def _parse_item_detail(self, raw: Dict[str, Any]) -> Dict[str, Any]:
        """
        Parse full item detail into a standardised format for the generator.

        Handles 3 common Codebeamer structures:
          1. Native testSteps array at top level (v3 API)
          2. customFields with step/action/precondition field names
          3. Plain description field (HTML or text)

        Extracts: id, name, description, test_steps, expected_results,
                  preconditions, custom_fields.
        """
        item: Dict[str, Any] = {
            "id": raw.get("id"),
            "name": raw.get("name", ""),
            "summary": raw.get("summary", ""),
            "description": _strip_html(raw.get("description", "")),
            "status": "",
            "priority": "",
            "test_steps": [],
            "expected_results": "",
            "preconditions": "",
            "custom_fields": {},
            "_source_structure": "unknown",  # debug: tells which branch was used
        }

        # ── Status & Priority ─────────────────────────────────────────────────
        if isinstance(raw.get("status"), dict):
            item["status"] = raw["status"].get("name", "")
        if isinstance(raw.get("priority"), dict):
            item["priority"] = raw["priority"].get("name", "")

        # ── Structure 1: Native testSteps array (top-level field) ─────────────
        # Codebeamer v3 sometimes exposes testSteps directly as:
        # [{"action": "...", "expectedResult": "...", "description": "..."}]
        native_steps = raw.get("testSteps", [])
        if isinstance(native_steps, list) and native_steps:
            item["_source_structure"] = "native_testSteps"
            parsed_steps = []
            for s in native_steps:
                if isinstance(s, dict):
                    parsed_steps.append({
                        "action": _strip_html(s.get("action", s.get("description", ""))),
                        "expected": _strip_html(s.get("expectedResult", s.get("expected", ""))),
                    })
                elif isinstance(s, str):
                    parsed_steps.append({"action": _strip_html(s), "expected": ""})
            item["test_steps"] = parsed_steps

        # ── Structure 2: customFields — scan all fields ───────────────────────
        # Common field name patterns in Vietnamese/English Codebeamer instances:
        # "Test Steps", "Action", "Precondition", "Expected Result", "Kịch bản"
        STEP_KEYWORDS = ["step", "action", "precondition", "ki\u1ecbch b\u1ea3n", "bu\u1edbc"]
        EXPECTED_KEYWORDS = ["expected", "result", "verify", "k\u1ebft qu\u1ea3", "m\u1ef9 k\u1ef3"]
        PRECONDITION_KEYWORDS = ["precondition", "prerequisite", "ti\u1ec1n \u0111i\u1ec1u ki\u1ec7n"]

        custom_fields = raw.get("customFields", [])
        if not isinstance(custom_fields, list):
            custom_fields = []

        for field in custom_fields:
            if not isinstance(field, dict):
                continue
            fname: str = field.get("name", "")
            fvalue = field.get("value", "")
            item["custom_fields"][fname] = fvalue

            fname_lower = fname.lower()

            # Preconditions
            if any(kw in fname_lower for kw in PRECONDITION_KEYWORDS):
                if isinstance(fvalue, str):
                    item["preconditions"] = _strip_html(fvalue)
                elif isinstance(fvalue, list):
                    item["preconditions"] = "; ".join(
                        _strip_html(str(v)) for v in fvalue
                    )

            # Test steps (only if native testSteps was NOT found)
            elif any(kw in fname_lower for kw in STEP_KEYWORDS):
                if not item["test_steps"]:  # don't overwrite native testSteps
                    item["_source_structure"] = "customField_steps"
                    if isinstance(fvalue, list):
                        parsed = []
                        for v in fvalue:
                            if isinstance(v, dict):
                                parsed.append({
                                    "action": _strip_html(v.get("action", v.get("description", str(v)))),
                                    "expected": _strip_html(v.get("expectedResult", v.get("expected", ""))),
                                })
                            else:
                                parsed.append({"action": _strip_html(str(v)), "expected": ""})
                        item["test_steps"] = parsed
                    elif isinstance(fvalue, str) and fvalue.strip():
                        item["_source_structure"] = "customField_text"
                        lines = [ln.strip() for ln in re.split(r"[\n;]", fvalue) if ln.strip()]
                        item["test_steps"] = [{"action": _strip_html(ln), "expected": ""} for ln in lines]

            # Expected results
            elif any(kw in fname_lower for kw in EXPECTED_KEYWORDS):
                if isinstance(fvalue, str):
                    item["expected_results"] = _strip_html(fvalue)
                elif isinstance(fvalue, list):
                    item["expected_results"] = "; ".join(
                        _strip_html(v.get("expectedResult", str(v))) if isinstance(v, dict) else _strip_html(str(v))
                        for v in fvalue
                    )

        # ── Structure 3: Fallback — use description as test intent ────────────
        # If no test steps found in any field, treat description as the test intent.
        if not item["test_steps"] and item["description"]:
            item["_source_structure"] = "description_only"
            item["test_steps"] = [{"action": item["description"], "expected": ""}]

        return item


# ── Module-level singleton ──────────────────────────────────────────────────────

_codebeamer_service: CodebeamerService | None = None


def get_codebeamer_service() -> CodebeamerService:
    """Return the global CodebeamerService singleton."""
    global _codebeamer_service
    if _codebeamer_service is None:
        _codebeamer_service = CodebeamerService()
    return _codebeamer_service
