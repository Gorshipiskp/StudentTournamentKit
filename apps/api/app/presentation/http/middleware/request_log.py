"""One line per action or failure. Successful health checks stay out of the file."""

from __future__ import annotations

import logging
import time

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.presentation.http.middleware.correlation import get_correlation_id

logger = logging.getLogger("stk.http")

_QUIET_OK = {"/health", "/ready"}
_SECRET_MARKERS = ("token", "password", "secret", "authorization", "signature")
_DETAIL_HEADER = "X-STK-Error"


class RequestLogMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            logger.exception(
                "http_crash method=%s path=%s request_id=%s",
                request.method,
                request.url.path,
                get_correlation_id(),
            )
            raise
        status = response.status_code
        path = request.url.path
        quiet = path in _QUIET_OK and request.method == "GET" and status < 400
        if quiet or (request.method in {"GET", "HEAD", "OPTIONS"} and status < 400):
            return response
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        detail = response.headers.get(_DETAIL_HEADER, "")
        if _DETAIL_HEADER in response.headers:
            del response.headers[_DETAIL_HEADER]
        line = (
            "http method=%s path=%s status=%s ms=%s request_id=%s"
            % (request.method, path, status, elapsed_ms, get_correlation_id())
        )
        if detail:
            line = f"{line} detail={detail}"
        if status >= 500:
            logger.error(line)
        elif status >= 400:
            logger.warning(line)
        else:
            logger.info(line)
        return response


def safe_detail(detail: object) -> str:
    text = detail if isinstance(detail, str) else "see status"
    text = " ".join(text.split())
    if any(marker in text.lower() for marker in _SECRET_MARKERS):
        return "redacted"
    return text[:180]


def note_http_error(response: Response, detail: object) -> Response:
    response.headers[_DETAIL_HEADER] = safe_detail(detail).encode("ascii", "backslashreplace").decode("ascii")
    return response
