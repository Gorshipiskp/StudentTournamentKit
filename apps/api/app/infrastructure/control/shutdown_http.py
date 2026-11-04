"""Local switch so a receiver can ask the API to leave. Port stays on this machine."""

from __future__ import annotations

import logging
import os
import secrets
import signal
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from app.infrastructure.logging_file import log_dir
from app.infrastructure.security.constant_time import secrets_equal

log = logging.getLogger("stk.control")


def ensure_control_secret(path: Path) -> str:
    try:
        current = path.read_text(encoding="utf-8").strip()
    except OSError:
        current = ""
    if current:
        return current
    path.parent.mkdir(parents=True, exist_ok=True)
    secret = secrets.token_hex(32)
    path.write_text(secret, encoding="utf-8")
    return secret


def control_decision(method: str, path: str, header: str | None, secret: str) -> int:
    if not secret or not secrets_equal(header, secret):
        return 403
    if method == "POST" and path.rstrip("/") == "/v1/shutdown":
        return 200
    return 404


def start_control_server() -> None:
    port_raw = os.environ.get("STK_API_CONTROL_PORT", "27111").strip() or "27111"
    try:
        port = int(port_raw)
    except ValueError:
        log.warning("api control port ignored")
        return
    secret = ensure_control_secret(log_dir() / "api.control")

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:  # noqa: N802
            code = control_decision("POST", self.path, self.headers.get("X-STK-Control"), secret)
            self.send_response(code)
            self.end_headers()
            if code == 200:
                self.wfile.write(b'{"status":"stopping"}')
                threading.Thread(target=_stop_process, daemon=True).start()

        def log_message(self, fmt: str, *args) -> None:
            return

    try:
        server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    except OSError:
        log.warning("api control port %s is busy", port)
        return

    thread = threading.Thread(target=server.serve_forever, name="stk-api-control", daemon=True)
    thread.start()
    log.info("api control listening on 127.0.0.1:%s", port)


def _stop_process() -> None:
    log.info("api stopping")
    # Windows serves SIGINT to the same handler Ctrl+C uses. SIGTERM there does not stop uvicorn.
    signal.raise_signal(signal.SIGINT if os.name == "nt" else signal.SIGTERM)
