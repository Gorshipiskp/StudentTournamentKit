"""Dev Desk API — local process orchestrator (TZ012). Bind 127.0.0.1 only."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from server.actions import launch_live_cs2
from server.env_load import load_root_dotenv
from server.platform import organizer_bearer_from_env, platform_base, platform_request
from server.processes import describe, get_spec, list_processes, resolved_specs, start_process, stop_process
from server.registry import get_match_id, set_match_id

load_root_dotenv()

app = FastAPI(title="STK Dev Desk", version="0.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5199",
        "http://localhost:5199",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)


class CreateMatchBody(BaseModel):
    match_id: str | None = Field(default=None, max_length=64)
    map_name: str | None = None


class LiveCs2Body(BaseModel):
    match_id: str = Field(min_length=1, max_length=64)


class StartProcessBody(BaseModel):
    match_id: str | None = Field(default=None, max_length=64)


class MatchContextBody(BaseModel):
    match_id: str | None = Field(default=None, max_length=64)


class OrganizerLoginBody(BaseModel):
    username: str = Field(default="organizer", max_length=64)
    password: str = Field(min_length=1, max_length=256)


class StaffLinksBody(BaseModel):
    access_token: str = Field(min_length=1, max_length=4096)


@app.get("/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "role": "dev-desk", "bind": "127.0.0.1:7199"}


@app.get("/api/processes")
def api_list_processes() -> dict[str, Any]:
    return {"items": list_processes()}


@app.get("/api/processes/{process_id}")
def api_get_process(process_id: str) -> dict[str, Any]:
    specs = {s.id: s for s in resolved_specs()}
    spec = specs.get(process_id)
    if spec is None:
        raise HTTPException(status_code=404, detail="process not found")
    return describe(spec)


@app.post("/api/processes/{process_id}/start")
def api_start(process_id: str, body: StartProcessBody | None = None) -> dict[str, Any]:
    if get_spec(process_id) is None and process_id not in {s.id for s in resolved_specs()}:
        raise HTTPException(status_code=404, detail="process not found")
    match_id = body.match_id if body else None
    try:
        return start_process(process_id, match_id=match_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001 — surface start failures to UI
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/api/context")
def api_get_context() -> dict[str, Any]:
    return {"match_id": get_match_id()}


@app.put("/api/context")
def api_put_context(body: MatchContextBody) -> dict[str, Any]:
    set_match_id(body.match_id)
    return {"match_id": get_match_id()}


@app.post("/api/processes/{process_id}/stop")
def api_stop(process_id: str) -> dict[str, Any]:
    try:
        return stop_process(process_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/api/platform/status")
def api_platform_status() -> dict[str, Any]:
    code, body = platform_request("GET", "/health")
    return {
        "base": platform_base(),
        "up": code == 200,
        "http_status": code,
        "detail": None if code == 200 else (body.get("detail") if isinstance(body, dict) else str(body)),
    }


@app.get("/api/platform/matches/{match_id}")
def api_get_match(match_id: str) -> dict[str, Any]:
    code, body = platform_request("GET", f"/api/v1/matches/{match_id}")
    if code == 404:
        raise HTTPException(status_code=404, detail="матч не найден на Platform API")
    if code >= 400:
        detail = body.get("detail") if isinstance(body, dict) else str(body)
        raise HTTPException(status_code=502 if code >= 500 else code, detail=str(detail))
    return body if isinstance(body, dict) else {"data": body}


@app.post("/api/platform/matches")
def api_create_match(body: CreateMatchBody) -> dict[str, Any]:
    payload: dict[str, Any] = {}
    if body.match_id and body.match_id.strip():
        payload["match_id"] = body.match_id.strip()
    if body.map_name and body.map_name.strip():
        payload["map_name"] = body.map_name.strip()
    bearer = organizer_bearer_from_env()
    if not bearer:
        raise HTTPException(
            status_code=401,
            detail="нужен STK_ORGANIZER_PASSWORD в .env — создание матча только для организатора",
        )
    code, resp = platform_request("POST", "/api/v1/matches", body=payload, bearer=bearer)
    if code >= 400:
        detail = resp.get("detail") if isinstance(resp, dict) else str(resp)
        raise HTTPException(status_code=502 if code >= 500 else code, detail=str(detail))
    return resp if isinstance(resp, dict) else {"data": resp}


@app.post("/api/platform/auth/login")
def api_platform_login(body: OrganizerLoginBody) -> dict[str, Any]:
    code, resp = platform_request(
        "POST",
        "/api/v1/auth/login",
        body={"username": body.username, "password": body.password},
    )
    if code == 401:
        raise HTTPException(status_code=401, detail="неверный логин или пароль организатора")
    if code >= 400:
        detail = resp.get("detail") if isinstance(resp, dict) else str(resp)
        raise HTTPException(status_code=502 if code >= 500 else code, detail=str(detail))
    return resp if isinstance(resp, dict) else {"data": resp}


@app.post("/api/platform/matches/{match_id}/staff-links")
def api_staff_links(match_id: str, body: StaffLinksBody) -> dict[str, Any]:
    code, resp = platform_request(
        "POST",
        f"/api/v1/matches/{match_id}/staff-links",
        bearer=body.access_token.strip(),
    )
    if code == 401:
        raise HTTPException(status_code=401, detail="нужен вход организатора — пароль в блоке комментаторов")
    if code == 404:
        raise HTTPException(status_code=404, detail="матч не найден на Platform API")
    if code >= 400:
        detail = resp.get("detail") if isinstance(resp, dict) else str(resp)
        raise HTTPException(status_code=502 if code >= 500 else code, detail=str(detail))
    return resp if isinstance(resp, dict) else {"data": resp}


@app.post("/api/actions/live-cs2")
def api_live_cs2(body: LiveCs2Body) -> dict[str, Any]:
    try:
        return launch_live_cs2(body.match_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
