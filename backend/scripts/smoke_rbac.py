"""End-to-end RBAC smoke test against a running local backend."""

from __future__ import annotations

import sys
from typing import Any

import httpx

from services.auth_service import get_auth_service


BASE_URL = "http://127.0.0.1:8000"


def token_for(user: dict[str, Any]) -> str:
    return get_auth_service().create_access_token({
        "sub": user["username"],
        "uid": user["id"],
        "role": user["role"],
    })


def request(
    client: httpx.Client,
    method: str,
    path: str,
    token: str,
    expected: int,
    **kwargs: Any,
) -> httpx.Response:
    response = client.request(
        method,
        path,
        headers={"Authorization": f"Bearer {token}"},
        **kwargs,
    )
    if response.status_code != expected:
        raise AssertionError(
            f"{method} {path}: expected {expected}, got {response.status_code}: {response.text}"
        )
    print(f"PASS {response.status_code} {method} {path}")
    return response


def main() -> int:
    auth = get_auth_service()
    super_user = auth.get_user("hiep2.nguyen")
    member_user = auth.get_user("usera_9f934510")
    if not super_user or not member_user:
        raise RuntimeError("Required local smoke-test users are missing")

    super_token = token_for(super_user)
    member_token = token_for(member_user)

    with httpx.Client(base_url=BASE_URL, timeout=15.0) as client:
        request(client, "GET", "/api/admin/users", super_token, 200)
        request(client, "GET", "/api/admin/runtime-config", super_token, 200)
        request(client, "GET", "/api/admin/runtime-config", member_token, 403)
        request(client, "POST", "/api/generator/browse", member_token, 403, json={"path": "."})
        request(
            client,
            "POST",
            "/api/codebeamer/connect",
            member_token,
            403,
            json={"base_url": "https://invalid.example", "username": "x", "password": "x"},
        )

        request(
            client,
            "PATCH",
            f"/api/admin/users/{member_user['id']}/role",
            super_token,
            200,
            json={"role": "admin"},
        )

        try:
            admin_token = token_for(member_user)
            request(client, "GET", "/api/admin/runtime-config", admin_token, 200)
            request(client, "PATCH", "/api/admin/runtime-config", admin_token, 403, json={})
            request(client, "POST", "/api/generator/browse", admin_token, 200, json={"path": "."})
            request(
                client,
                "POST",
                "/api/jenkins/connect",
                admin_token,
                403,
                json={"base_url": "https://invalid.example", "username": "x", "api_token": "x"},
            )
            request(client, "POST", "/api/admin/ollama/check", admin_token, 200)
            request(client, "POST", "/api/admin/exa-code/check", admin_token, 400)
        finally:
            request(
                client,
                "PATCH",
                f"/api/admin/users/{member_user['id']}/role",
                super_token,
                200,
                json={"role": "member"},
            )

        request(
            client,
            "PATCH",
            f"/api/admin/users/{super_user['id']}/role",
            super_token,
            400,
            json={"role": "member"},
        )

    print("RBAC smoke test completed successfully")
    return 0


if __name__ == "__main__":
    sys.exit(main())
