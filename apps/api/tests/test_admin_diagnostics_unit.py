"""Unit: organizer platform diagnostics (no live Docker required)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from app.application.commands.create_match import create_match
from app.application.commands.get_match_health import DEGRADED, HEALTHY, OFFLINE, UNKNOWN
from app.application.commands.get_platform_diagnostics import collect_platform_diagnostics
from app.domain.game_server.entities import GameServer
from app.domain.match.entities import MATCH_LIVE
from tests.fakes import InMemoryUnitOfWork


def test_diagnostics_database_and_mtx(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.application.commands.get_platform_diagnostics.check_database",
        lambda: True,
    )
    monkeypatch.setenv("MYSQL_HOST", "127.0.0.1")
    monkeypatch.delenv("STK_BROADCAST", raising=False)
    monkeypatch.setenv("MEDIAMTX_API_URL", "http://127.0.0.1:9997")
    monkeypatch.setenv("MEDIAMTX_WEBRTC_ADDITIONAL_HOSTS", "10.0.0.5")
    monkeypatch.setattr(
        "app.application.commands.get_platform_diagnostics._http_get_json",
        lambda *_a, **_k: {"itemCount": 0, "items": []},
    )
    uow = InMemoryUnitOfWork()
    body = collect_platform_diagnostics(uow)
    by_id = {c["id"]: c for c in body["checks"]}
    assert by_id["database"]["status"] == HEALTHY
    assert "База отвечает" in by_id["database"]["why"]
    assert by_id["mediamtx"]["status"] == HEALTHY
    assert by_id["whip"]["status"] == HEALTHY
    assert "Публикации нет" in by_id["whip"]["why"]
    assert by_id["ice"]["status"] == HEALTHY
    assert by_id["game_servers"]["status"] == UNKNOWN
    assert "fix" in by_id["game_servers"]


def test_diagnostics_mtx_down_and_stale_server(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.application.commands.get_platform_diagnostics.check_database",
        lambda: False,
    )
    monkeypatch.setenv("MYSQL_HOST", "127.0.0.1")
    monkeypatch.setenv("MEDIAMTX_API_URL", "http://127.0.0.1:9997")
    monkeypatch.setenv("MEDIAMTX_WEBRTC_ADDITIONAL_HOSTS", "127.0.0.1")

    def _boom(*_a, **_k):
        raise TimeoutError("down")

    monkeypatch.setattr(
        "app.application.commands.get_platform_diagnostics._http_get_json",
        _boom,
    )
    uow = InMemoryUnitOfWork()
    uow.game_servers.add(GameServer(id="srv_local", endpoint_url="http://127.0.0.1:27099"))
    body = collect_platform_diagnostics(uow)
    by_id = {c["id"]: c for c in body["checks"]}
    assert by_id["database"]["status"] == OFFLINE
    assert "fix" in by_id["database"]
    assert by_id["mediamtx"]["status"] == OFFLINE
    assert by_id["ice"]["status"] == DEGRADED
    assert by_id["gs:srv_local"]["status"] == DEGRADED
    assert "Dedicated" in by_id["gs:srv_local"]["why"]
    assert body["overall"] == OFFLINE


def test_diagnostics_live_match_lists_problems(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.application.commands.get_platform_diagnostics.check_database",
        lambda: True,
    )
    monkeypatch.setenv("MEDIAMTX_API_URL", "")
    monkeypatch.setenv("MEDIAMTX_WEBRTC_ADDITIONAL_HOSTS", "192.168.1.10")
    uow = InMemoryUnitOfWork()
    match = create_match(uow, match_id="m_diag", webhook_secret="s")
    match.status = MATCH_LIVE
    uow.matches.save(match)
    body = collect_platform_diagnostics(uow)
    assert body["matches"]
    row = body["matches"][0]
    assert row["match_id"] == "m_diag"
    titles = {p["title"] for p in row["problems"]}
    assert "Агент на ПК OBS" in titles
    assert "Табло в OBS" in titles


def test_diagnostics_fresh_heartbeat_healthy(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.application.commands.get_platform_diagnostics.check_database",
        lambda: True,
    )
    monkeypatch.setenv("MEDIAMTX_API_URL", "")
    monkeypatch.setenv("MEDIAMTX_WEBRTC_ADDITIONAL_HOSTS", "10.1.1.1")
    uow = InMemoryUnitOfWork()
    uow.game_servers.add(
        GameServer(
            id="srv_ok",
            endpoint_url="http://127.0.0.1:27099",
            last_heartbeat=datetime.now(UTC) - timedelta(seconds=5),
            bridge_version="0.3.9",
        )
    )
    body = collect_platform_diagnostics(uow)
    by_id = {c["id"]: c for c in body["checks"]}
    assert by_id["gs:srv_ok"]["status"] == HEALTHY
    assert "0.3.9" in by_id["gs:srv_ok"]["why"]


def test_redact_url_strips_userinfo() -> None:
    from app.application.commands.get_platform_diagnostics import _redact_url

    assert (
        _redact_url("http://user:s3cret@127.0.0.1:9997/v3")
        == "http://127.0.0.1:9997/v3"
    )
    assert _redact_url("http://127.0.0.1:9997") == "http://127.0.0.1:9997"
