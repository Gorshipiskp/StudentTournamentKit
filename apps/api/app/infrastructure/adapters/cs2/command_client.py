"""HTTP client: Platform → Fake/Bridge commands (no RCON)."""

from __future__ import annotations

import json
import logging
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Callable, Protocol

from app.infrastructure.adapters.cs2.hmac_util import sign_body

logger = logging.getLogger("stk.cs2.commands")


@dataclass(frozen=True)
class CommandAck:
    http_status: int | None
    ack_status: str | None
    error: str | None
    result: dict[str, Any] | None
    raw_body: str | None = None


class GameCommandTransport(Protocol):
    def send(
        self,
        *,
        endpoint_base: str,
        command_id: str,
        command_type: str,
        match_id: str,
        server_id: str | None,
        payload: dict[str, Any],
        correlation_id: str | None,
        command_secret: str | None = None,
    ) -> CommandAck: ...


class HttpGameCommandTransport:
    """POST {endpoint}/v1/commands — CONTRACT §4.

    The same command_id is sent again after a dropped connection or a 5xx.
    The bridge treats that id as a duplicate and returns the first result.
    """

    def __init__(
        self,
        *,
        timeout_sec: float = 5.0,
        attempts: int = 3,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.timeout_sec = timeout_sec
        self.attempts = max(1, attempts)
        self._sleep = sleep

    def send(
        self,
        *,
        endpoint_base: str,
        command_id: str,
        command_type: str,
        match_id: str,
        server_id: str | None,
        payload: dict[str, Any],
        correlation_id: str | None,
        command_secret: str | None = None,
    ) -> CommandAck:
        last: CommandAck | None = None
        for attempt in range(1, self.attempts + 1):
            last = self._once(
                endpoint_base=endpoint_base,
                command_id=command_id,
                command_type=command_type,
                match_id=match_id,
                server_id=server_id,
                payload=payload,
                correlation_id=correlation_id,
                command_secret=command_secret,
            )
            if not _should_retry(last) or attempt == self.attempts:
                return last
            logger.warning(
                "command retry type=%s match_id=%s command_id=%s attempt=%s error=%s",
                command_type,
                match_id,
                command_id,
                attempt,
                last.error,
            )
            self._sleep(0.25 if attempt == 1 else 0.75)
        assert last is not None
        return last

    def _once(
        self,
        *,
        endpoint_base: str,
        command_id: str,
        command_type: str,
        match_id: str,
        server_id: str | None,
        payload: dict[str, Any],
        correlation_id: str | None,
        command_secret: str | None = None,
    ) -> CommandAck:
        base = endpoint_base.rstrip("/")
        url = f"{base}/v1/commands"
        body = {
            "command_id": command_id,
            "type": command_type,
            "match_id": match_id,
            "server_id": server_id,
            "timestamp": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z",
            "correlation_id": correlation_id,
            "payload": payload,
        }
        raw = json.dumps(body, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if command_secret:
            headers["X-STK-Signature"] = sign_body(command_secret, raw)
        req = urllib.request.Request(
            url,
            data=raw,
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_sec) as resp:
                text = resp.read().decode("utf-8", errors="replace")
                return _parse_ack(resp.status, text)
        except urllib.error.HTTPError as exc:
            text = exc.read().decode("utf-8", errors="replace")
            logger.warning("command HTTP %s: %s", exc.code, text[:200])
            parsed = _parse_ack(exc.code, text)
            if parsed.ack_status is None:
                return CommandAck(
                    http_status=exc.code,
                    ack_status="failed",
                    error=f"HTTP {exc.code}",
                    result=None,
                    raw_body=text,
                )
            return parsed
        except urllib.error.URLError as exc:
            logger.warning("command URL error: %s", exc.reason)
            return CommandAck(
                http_status=None,
                ack_status="failed",
                error=str(exc.reason),
                result=None,
            )


def _should_retry(ack: CommandAck) -> bool:
    if ack.http_status is None:
        return True
    return ack.http_status == 408 or ack.http_status == 429 or ack.http_status >= 500


def _parse_ack(http_status: int, text: str) -> CommandAck:
    try:
        data = json.loads(text or "{}")
    except json.JSONDecodeError:
        return CommandAck(
            http_status=http_status,
            ack_status="failed",
            error="invalid ack JSON",
            result=None,
            raw_body=text,
        )
    if not isinstance(data, dict):
        return CommandAck(
            http_status=http_status,
            ack_status="failed",
            error="ack not object",
            result=None,
            raw_body=text,
        )
    status = data.get("status")
    if not isinstance(status, str):
        status = "failed" if http_status >= 400 else None
    result = data.get("result")
    if result is not None and not isinstance(result, dict):
        result = {"value": result}
    return CommandAck(
        http_status=http_status,
        ack_status=status,
        error=data.get("error") if isinstance(data.get("error"), str) else None,
        result=result,
        raw_body=text,
    )
