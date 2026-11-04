"""Proxy helpers to local Platform API (:8000) — no secrets logged."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any


def platform_base() -> str:
    port = (os.environ.get("API_PORT") or "8000").strip() or "8000"
    return f"http://127.0.0.1:{port}"


def organizer_bearer_from_env() -> str | None:
    """Login using root .env — desk binds 127.0.0.1 only."""
    user = (os.environ.get("STK_ORGANIZER_USERNAME") or "organizer").strip()
    password = (os.environ.get("STK_ORGANIZER_PASSWORD") or "").strip()
    if not password:
        return None
    code, resp = platform_request(
        "POST",
        "/api/v1/auth/login",
        body={"username": user, "password": password},
    )
    if code != 200 or not isinstance(resp, dict):
        return None
    token = resp.get("access_token")
    return str(token) if isinstance(token, str) and token else None


def platform_request(
    method: str,
    path: str,
    *,
    body: dict[str, Any] | None = None,
    bearer: str | None = None,
    timeout: float = 8.0,
) -> tuple[int, Any]:
    url = platform_base().rstrip("/") + path
    data = None
    headers = {"Accept": "application/json"}
    if bearer:
        headers["Authorization"] = f"Bearer {bearer}"
    if body is not None:
        raw = json.dumps(body).encode("utf-8")
        data = raw
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            text = resp.read().decode("utf-8") or "{}"
            try:
                parsed: Any = json.loads(text)
            except json.JSONDecodeError:
                parsed = {"raw": text}
            return int(resp.status), parsed
    except urllib.error.HTTPError as exc:
        text = exc.read().decode("utf-8") if exc.fp else ""
        detail: Any
        try:
            detail = json.loads(text) if text else {"detail": str(exc.reason)}
        except json.JSONDecodeError:
            detail = {"detail": text or str(exc.reason)}
        return int(exc.code), detail
    except urllib.error.URLError as exc:
        return 503, {"detail": f"Platform API недоступен ({platform_base()}): {exc.reason}"}
