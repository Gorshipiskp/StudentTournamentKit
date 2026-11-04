"""Organizer .env editor — GET/PATCH + export/import. Never log values."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from app.application.commands.manage_env import (
    EnvFileError,
    export_env,
    import_env,
    list_env,
    upsert_env,
)
from app.presentation.http.deps.organizer_auth import RequireOrganizer

router = APIRouter(prefix="/api/v1/admin/env", tags=["admin-env"])


class EnvPatchBody(BaseModel):
    values: dict[str, str] = Field(default_factory=dict)


class EnvImportBody(BaseModel):
    content: str
    mode: str = "merge"


def _err(exc: EnvFileError) -> HTTPException:
    return HTTPException(status_code=400, detail=exc.message)


@router.get("")
def get_env(
    _session: RequireOrganizer,
    reveal: bool = Query(default=False),
) -> dict[str, Any]:
    try:
        return list_env(reveal=reveal)
    except EnvFileError as exc:
        raise _err(exc) from exc


@router.patch("")
def patch_env(body: EnvPatchBody, _session: RequireOrganizer) -> dict[str, Any]:
    try:
        return upsert_env(body.values)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except EnvFileError as exc:
        raise _err(exc) from exc


@router.get("/export")
def get_env_export(_session: RequireOrganizer) -> dict[str, Any]:
    try:
        return export_env()
    except EnvFileError as exc:
        raise _err(exc) from exc


@router.post("/import")
def post_env_import(body: EnvImportBody, _session: RequireOrganizer) -> dict[str, Any]:
    try:
        return import_env(body.content, mode=body.mode)
    except EnvFileError as exc:
        raise _err(exc) from exc
