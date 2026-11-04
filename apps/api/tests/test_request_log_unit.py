"""Request log: actions and failures only, no secrets, no health spam."""

from __future__ import annotations

import logging

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from app.presentation.http.middleware.request_log import RequestLogMiddleware, note_http_error


def _app() -> FastAPI:
    app = FastAPI()
    app.add_middleware(RequestLogMiddleware)

    @app.exception_handler(HTTPException)
    async def log_http_error(_request, exc: HTTPException):
        from fastapi.responses import JSONResponse

        response = JSONResponse({"detail": exc.detail}, status_code=exc.status_code)
        return note_http_error(response, exc.detail)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/api/v1/matches")
    def create_match() -> dict[str, str]:
        return {"match_id": "m1"}

    @app.get("/missing")
    def missing() -> None:
        raise HTTPException(status_code=404, detail="match not found")

    @app.post("/login")
    def login() -> None:
        raise HTTPException(status_code=401, detail="bad token value")

    return app


def test_request_log_keeps_actions_and_hides_noise(caplog) -> None:
    client = TestClient(_app())
    with caplog.at_level(logging.INFO, logger="stk.http"):
        assert client.get("/health").status_code == 200
        assert client.post("/api/v1/matches").status_code == 200
        assert client.get("/missing").status_code == 404
        assert client.post("/login").status_code == 401

    messages = [record.message for record in caplog.records if record.name == "stk.http"]
    assert not any("path=/health" in message for message in messages)
    assert any("method=POST path=/api/v1/matches status=200" in message for message in messages)
    assert any("path=/missing status=404" in message and "detail=match not found" in message for message in messages)
    assert any("path=/login status=401" in message and "detail=redacted" in message for message in messages)
    assert all("bad token value" not in message for message in messages)
