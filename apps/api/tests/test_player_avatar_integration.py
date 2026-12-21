"""Integration: POST player avatar → public GET bytes."""

from __future__ import annotations

import io
import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.domain.tournament.team_entities import AVATAR_MAX_BYTES
from app.infrastructure.persistence.db import check_database, reset_engine_cache
from app.infrastructure.persistence.session import reset_session_factory_cache
from app.main import app

_TINY_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00"
    b"\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _configure_host_mysql() -> None:
    os.environ.setdefault("MYSQL_HOST", "127.0.0.1")
    os.environ.setdefault("MYSQL_PORT", "3307")
    os.environ.setdefault("MYSQL_USER", "stk")
    os.environ.setdefault("MYSQL_PASSWORD", "changeme_stk_dev")
    os.environ.setdefault("MYSQL_DATABASE", "stk")
    os.environ.setdefault("STK_SESSION_SECRET", "dev_session_secret_change_me")
    os.environ.setdefault("STK_ORGANIZER_USERNAME", "organizer")
    os.environ.setdefault("STK_ORGANIZER_PASSWORD", "changeme_organizer")
    reset_engine_cache()
    reset_session_factory_cache()


@pytest.fixture(scope="module")
def mysql_ready() -> None:
    _configure_host_mysql()
    if not check_database():
        pytest.skip("MySQL not reachable (start infra/platform compose)")


@pytest.fixture
def client(mysql_ready: None) -> TestClient:
    return TestClient(app)


def _login(client: TestClient) -> str:
    r = client.post(
        "/api/v1/auth/login",
        json={"username": "organizer", "password": "changeme_organizer"},
    )
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _make_player(client: TestClient, token: str) -> str:
    suffix = uuid4().hex[:6]
    t = client.post(
        "/api/v1/tournaments",
        headers=_auth(token),
        json={"name": f"Av-{suffix}", "format": "single_elim", "settings": {}},
    )
    assert t.status_code == 200, t.text
    tid = t.json()["id"]
    team = client.post(
        f"/api/v1/tournaments/{tid}/teams",
        headers=_auth(token),
        json={"name": f"T-{suffix}"},
    )
    assert team.status_code == 200, team.text
    pl = client.post(
        f"/api/v1/tournaments/{tid}/teams/{team.json()['id']}/players",
        headers=_auth(token),
        json={"nickname": "face"},
    )
    assert pl.status_code == 200, pl.text
    return pl.json()["id"]


def _assert_fallback(client: TestClient, pid: str) -> None:
    fallback = client.get(f"/api/v1/players/{pid}/avatar")
    assert fallback.status_code == 200
    assert fallback.headers["content-type"].startswith("image/svg+xml")
    assert b"<svg" in fallback.content and b"<text" in fallback.content


def test_upload_get_bytes_then_delete(client: TestClient) -> None:
    token = _login(client)
    pid = _make_player(client, token)
    _assert_fallback(client, pid)

    up = client.post(
        f"/api/v1/players/{pid}/avatar",
        headers=_auth(token),
        files={"avatar": ("face.png", io.BytesIO(_TINY_PNG), "image/png")},
    )
    assert up.status_code == 200, up.text
    body = up.json()
    assert body["has_avatar"] is True
    assert body["avatar_url"].startswith(f"/api/v1/players/{pid}/avatar?v=")

    got = client.get(f"/api/v1/players/{pid}/avatar")
    assert got.status_code == 200
    assert got.content == _TINY_PNG
    assert got.headers["content-type"].startswith("image/png")

    gone = client.delete(f"/api/v1/players/{pid}/avatar", headers=_auth(token))
    assert gone.status_code == 200, gone.text
    assert gone.json()["has_avatar"] is False
    _assert_fallback(client, pid)


def test_avatar_too_large_rejected(client: TestClient) -> None:
    token = _login(client)
    pid = _make_player(client, token)
    big = client.post(
        f"/api/v1/players/{pid}/avatar",
        headers=_auth(token),
        files={
            "avatar": (
                "big.png",
                io.BytesIO(b"x" * (AVATAR_MAX_BYTES + 1)),
                "image/png",
            )
        },
    )
    assert big.status_code == 400
    assert "2 МБ" in big.json()["detail"]
    _assert_fallback(client, pid)
