"""
services/jenkins_service.py — Jenkins REST API client.

Handles connection testing, job listing, build triggering,
and console log streaming for a Jenkins CI server.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, Generator, List, Optional

import httpx

logger = logging.getLogger(__name__)


class JenkinsService:
    """
    Singleton service for Jenkins REST API integration.
    Uses HTTP Basic Auth with API token.
    """

    _instance: JenkinsService | None = None

    def __new__(cls) -> "JenkinsService":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._base_url = None
            cls._instance._username = None
            cls._instance._api_token = None
            cls._instance._connected = False
        return cls._instance

    # ── Connection ────────────────────────────────────────────────────────────

    def connect(self, base_url: str, username: str, api_token: str) -> Dict[str, Any]:
        """Test connection to Jenkins and store credentials."""
        base_url = base_url.rstrip("/")
        try:
            with httpx.Client(timeout=15.0, verify=False) as client:
                response = client.get(
                    f"{base_url}/api/json?tree=nodeName,version",
                    auth=(username, api_token),
                )
                if response.status_code == 200:
                    data = response.json()
                    self._base_url = base_url
                    self._username = username
                    self._api_token = api_token
                    self._connected = True
                    logger.info("Connected to Jenkins: %s", base_url)
                    return {
                        "success": True,
                        "node": data.get("nodeName", "master"),
                        "url": base_url,
                    }
                elif response.status_code == 401:
                    return {"success": False, "error": "Invalid credentials"}
                else:
                    return {
                        "success": False,
                        "error": f"HTTP {response.status_code}: {response.text[:200]}",
                    }
        except httpx.ConnectError:
            return {"success": False, "error": f"Connection refused: {base_url}"}
        except Exception as exc:
            return {"success": False, "error": str(exc)}

    def is_connected(self) -> bool:
        return self._connected

    def disconnect(self) -> None:
        self._base_url = None
        self._username = None
        self._api_token = None
        self._connected = False

    # ── Jobs ──────────────────────────────────────────────────────────────────

    def get_jobs(self) -> List[Dict[str, Any]]:
        """Fetch all top-level Jenkins jobs."""
        self._ensure_connected()
        try:
            with httpx.Client(timeout=20.0, verify=False) as client:
                response = client.get(
                    f"{self._base_url}/api/json?tree=jobs[name,url,color,lastBuild[number,result]]",
                    auth=(self._username, self._api_token),
                )
                response.raise_for_status()
                data = response.json()
                jobs = data.get("jobs", [])
                return [
                    {
                        "name": j.get("name"),
                        "url": j.get("url"),
                        "status": self._color_to_status(j.get("color", "")),
                        "last_build": j.get("lastBuild"),
                    }
                    for j in jobs
                ]
        except Exception as exc:
            logger.error("Failed to fetch Jenkins jobs: %s", exc)
            raise

    # ── Build Trigger ─────────────────────────────────────────────────────────

    def trigger_build(
        self,
        job_name: str,
        parameters: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """
        Trigger a Jenkins build, with optional parameters.

        Returns the queue item URL (can be used to track build number).
        """
        self._ensure_connected()
        crumb = self._get_crumb()

        headers = {"Content-Type": "application/x-www-form-urlencoded"}
        if crumb:
            headers[crumb["crumbRequestField"]] = crumb["crumb"]

        try:
            with httpx.Client(timeout=20.0, verify=False) as client:
                if parameters:
                    url = f"{self._base_url}/job/{job_name}/buildWithParameters"
                    response = client.post(
                        url,
                        auth=(self._username, self._api_token),
                        headers=headers,
                        data=parameters,
                    )
                else:
                    url = f"{self._base_url}/job/{job_name}/build"
                    response = client.post(
                        url,
                        auth=(self._username, self._api_token),
                        headers=headers,
                    )

                if response.status_code in (200, 201):
                    queue_url = response.headers.get("Location", "")
                    # Try to get build number from queue
                    build_number = self._resolve_build_number(job_name, queue_url)
                    return {
                        "success": True,
                        "job_name": job_name,
                        "queue_url": queue_url,
                        "build_number": build_number,
                    }
                else:
                    return {
                        "success": False,
                        "error": f"HTTP {response.status_code}: {response.text[:200]}",
                    }
        except Exception as exc:
            logger.error("Failed to trigger Jenkins build %s: %s", job_name, exc)
            return {"success": False, "error": str(exc)}

    def get_build_status(self, job_name: str, build_number: int) -> Dict[str, Any]:
        """Fetch build status and summary."""
        self._ensure_connected()
        try:
            with httpx.Client(timeout=15.0, verify=False) as client:
                response = client.get(
                    f"{self._base_url}/job/{job_name}/{build_number}/api/json",
                    auth=(self._username, self._api_token),
                )
                response.raise_for_status()
                data = response.json()
                return {
                    "number": data.get("number"),
                    "building": data.get("building", False),
                    "result": data.get("result"),  # SUCCESS, FAILURE, ABORTED, UNSTABLE, None
                    "duration": data.get("duration", 0),
                    "timestamp": data.get("timestamp"),
                    "url": data.get("url"),
                }
        except Exception as exc:
            logger.error("Failed to get build status: %s", exc)
            raise

    def stream_console_log(
        self,
        job_name: str,
        build_number: int,
        start: int = 0,
    ) -> Generator[str, None, None]:
        """
        Stream progressive console log via SSE.

        Yields SSE-formatted strings.
        """
        import json

        offset = start
        while True:
            try:
                with httpx.Client(timeout=30.0, verify=False) as client:
                    response = client.get(
                        f"{self._base_url}/job/{job_name}/{build_number}/logText/progressiveText",
                        auth=(self._username, self._api_token),
                        params={"start": offset},
                    )
                    if response.status_code != 200:
                        yield f"data: {json.dumps({'type': 'error', 'message': f'HTTP {response.status_code}'})}\n\n"
                        break

                    text = response.text
                    more_data = response.headers.get("X-More-Data", "false").lower() == "true"
                    new_offset = int(response.headers.get("X-Text-Size", offset + len(text.encode())))

                    if text:
                        for log_line in text.splitlines():
                            yield f"data: {json.dumps({'type': 'log', 'line': log_line})}\n\n"

                    offset = new_offset

                    if not more_data:
                        # Build finished — get final status
                        status = self.get_build_status(job_name, build_number)
                        yield f"data: {json.dumps({'type': 'complete', 'result': status.get('result', 'UNKNOWN'), 'build': status})}\n\n"
                        break

                    time.sleep(2)  # Poll every 2 seconds

            except Exception as exc:
                logger.error("Console log stream error: %s", exc)
                yield f"data: {json.dumps({'type': 'error', 'message': str(exc)})}\n\n"
                break

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _get_crumb(self) -> Optional[Dict[str, str]]:
        """Fetch Jenkins CSRF crumb (if CSRF protection is enabled)."""
        try:
            with httpx.Client(timeout=10.0, verify=False) as client:
                r = client.get(
                    f"{self._base_url}/crumbIssuer/api/json",
                    auth=(self._username, self._api_token),
                )
                if r.status_code == 200:
                    return r.json()
        except Exception:
            pass
        return None

    def _resolve_build_number(self, job_name: str, queue_url: str) -> Optional[int]:
        """Poll the queue to resolve build number (wait up to 10s)."""
        if not queue_url:
            return None
        for _ in range(5):
            time.sleep(2)
            try:
                with httpx.Client(timeout=10.0, verify=False) as client:
                    r = client.get(
                        f"{queue_url}api/json",
                        auth=(self._username, self._api_token),
                    )
                    if r.status_code == 200:
                        data = r.json()
                        exe = data.get("executable")
                        if exe:
                            return exe.get("number")
            except Exception:
                pass
        return None

    def _ensure_connected(self) -> None:
        if not self._connected:
            raise RuntimeError("Not connected to Jenkins. Call connect() first.")

    @staticmethod
    def _color_to_status(color: str) -> str:
        mapping = {
            "blue": "SUCCESS",
            "blue_anime": "RUNNING",
            "red": "FAILED",
            "red_anime": "RUNNING",
            "yellow": "UNSTABLE",
            "grey": "NOT_BUILT",
            "disabled": "DISABLED",
            "aborted": "ABORTED",
            "notbuilt": "NOT_BUILT",
        }
        return mapping.get(color.lower(), "UNKNOWN")


# ── Module-level singleton ─────────────────────────────────────────────────────

_jenkins_service: JenkinsService | None = None


def get_jenkins_service() -> JenkinsService:
    global _jenkins_service
    if _jenkins_service is None:
        _jenkins_service = JenkinsService()
    return _jenkins_service
