"""Pause and other game commands are sent again when the link drops."""

from __future__ import annotations

import io
import json
import urllib.error
from urllib.request import Request

from app.infrastructure.adapters.cs2.command_client import HttpGameCommandTransport


class _Resp:
    def __init__(self, status: int, body: str) -> None:
        self.status = status
        self._body = body.encode()

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> "_Resp":
        return self

    def __exit__(self, *args: object) -> None:
        return None


def test_command_retries_then_confirms(monkeypatch) -> None:
    seen: list[bytes] = []

    def fake_urlopen(req: Request, timeout: float = 0) -> _Resp:
        seen.append(req.data or b"")
        if len(seen) < 3:
            raise urllib.error.URLError("connection reset")
        return _Resp(200, json.dumps({"status": "confirmed", "result": {"ok": True}}))

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    transport = HttpGameCommandTransport(sleep=lambda _seconds: None)
    ack = transport.send(
        endpoint_base="http://127.0.0.1:27099",
        command_id="cmd-1",
        command_type="PauseMatch",
        match_id="m1",
        server_id="srv",
        payload={},
        correlation_id=None,
    )
    assert ack.ack_status == "confirmed"
    assert len(seen) == 3
    ids = {json.loads(body)["command_id"] for body in seen}
    assert ids == {"cmd-1"}


def test_command_signs_the_body_when_a_secret_is_set(monkeypatch) -> None:
    seen: list[str] = []

    def fake_urlopen(req: Request, timeout: float = 0) -> _Resp:
        seen.append(req.get_header("X-stk-signature") or "")
        return _Resp(200, json.dumps({"status": "confirmed", "result": {}}))

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    transport = HttpGameCommandTransport(sleep=lambda _seconds: None)
    ack = transport.send(
        endpoint_base="http://127.0.0.1:27099",
        command_id="cmd-sig",
        command_type="PauseMatch",
        match_id="m1",
        server_id="srv",
        payload={},
        correlation_id=None,
        command_secret="real-secret",
    )
    assert ack.ack_status == "confirmed"
    assert seen[0].startswith("sha256=")
    assert "real-secret" not in seen[0]


def test_command_does_not_retry_client_error(monkeypatch) -> None:
    calls = {"n": 0}

    def fake_urlopen(req: Request, timeout: float = 0) -> _Resp:
        calls["n"] += 1
        raise urllib.error.HTTPError(
            req.full_url,
            400,
            "bad",
            hdrs=None,  # type: ignore[arg-type]
            fp=io.BytesIO(b'{"status":"failed","error":"unknown_type"}'),
        )

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    transport = HttpGameCommandTransport(sleep=lambda _seconds: None)
    ack = transport.send(
        endpoint_base="http://127.0.0.1:27099",
        command_id="cmd-2",
        command_type="Nope",
        match_id="m1",
        server_id="srv",
        payload={},
        correlation_id=None,
    )
    assert calls["n"] == 1
    assert ack.http_status == 400
    assert ack.ack_status == "failed"
