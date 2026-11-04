"""Organizer Bearer for HTTP integration tests."""

from __future__ import annotations

import os

from fastapi.testclient import TestClient


def organizer_headers(client: TestClient) -> dict[str, str]:
    user = os.environ.get("STK_ORGANIZER_USERNAME") or "organizer"
    password = os.environ.get("STK_ORGANIZER_PASSWORD") or "changeme_organizer"
    response = client.post(
        "/api/v1/auth/login",
        json={"username": user, "password": password},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}
