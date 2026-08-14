"""TCP / HTTP probes for process health."""

from __future__ import annotations

import socket
import urllib.error
import urllib.request
from typing import Any


def port_open(host: str, port: int, *, timeout: float = 0.35) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def http_ok(url: str, *, timeout: float = 0.8) -> bool:
    try:
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return 200 <= int(resp.status) < 500
    except (urllib.error.URLError, TimeoutError, ValueError, OSError):
        return False


def probe_process(
    *,
    host: str,
    port: int | None,
    health_url: str | None,
) -> dict[str, Any]:
    if port is None:
        return {"running": False, "detail": "no port"}
    open_ = port_open(host, port)
    if not open_:
        return {"running": False, "detail": f"port {port} closed"}
    if health_url:
        if http_ok(health_url):
            return {"running": True, "detail": f"port {port} + http ok"}
        return {"running": True, "detail": f"port {port} open (http not ready)"}
    return {"running": True, "detail": f"port {port} open"}
