"""Unit: probes + registry (no live services required)."""

from __future__ import annotations

import json
from pathlib import Path

from server import probes, registry


def test_port_closed_on_unused_port() -> None:
    assert probes.port_open("127.0.0.1", 59999) is False


def test_probe_process_closed() -> None:
    result = probes.probe_process(host="127.0.0.1", port=59999, health_url=None)
    assert result["running"] is False


def test_registry_roundtrip(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("TEMP", str(tmp_path))
    registry.remember_pid("api", 424242, command="test")
    assert registry.tracked_pid("api") == 424242
    data = json.loads(registry.registry_path().read_text(encoding="utf-8"))
    assert data["processes"]["api"]["pid"] == 424242
    registry.forget_pid("api")
    assert registry.tracked_pid("api") is None


def test_list_processes_shape() -> None:
    from server.processes import list_processes

    items = list_processes()
    ids = {i["id"] for i in items}
    assert {"api", "overlay", "dashboard", "judge", "mediamtx", "agent"} <= ids
    agent = next(i for i in items if i["id"] == "agent")
    assert agent["needs_match"] is True
    for item in items:
        assert "title" in item
        assert "running" in item
        if item["id"] != "agent":
            assert item["needs_match"] is False


def test_context_match_roundtrip(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("TEMP", str(tmp_path))
    registry.set_match_id("m_desk")
    assert registry.get_match_id() == "m_desk"
    registry.set_match_id(None)
    assert registry.get_match_id() is None


def test_launch_live_cs2_rejects_bad_id() -> None:
    from server.actions import launch_live_cs2

    try:
        launch_live_cs2("../evil")
        raise AssertionError("expected ValueError")
    except ValueError:
        pass


def test_organizer_bearer_from_env_requires_password(monkeypatch) -> None:
    from server import platform

    monkeypatch.delenv("STK_ORGANIZER_PASSWORD", raising=False)
    monkeypatch.setenv("STK_ORGANIZER_USERNAME", "organizer")
    assert platform.organizer_bearer_from_env() is None


def test_platform_base_default(monkeypatch) -> None:
    from server import platform

    monkeypatch.delenv("API_PORT", raising=False)
    assert platform.platform_base() == "http://127.0.0.1:8000"
    monkeypatch.setenv("API_PORT", "8010")
    assert platform.platform_base() == "http://127.0.0.1:8010"


def test_docker_engine_hint() -> None:
    from server.processes import _docker_engine_hint

    msg = _docker_engine_hint(
        'error during connect: open //./pipe/dockerDesktopLinuxEngine: cannot find the file specified'
    )
    assert msg is not None
    assert "Docker Desktop" in msg
