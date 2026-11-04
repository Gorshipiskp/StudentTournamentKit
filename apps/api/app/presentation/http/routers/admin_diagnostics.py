"""Organizer platform diagnostics."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from app.application.commands.get_platform_diagnostics import collect_platform_diagnostics
from app.infrastructure.persistence.unit_of_work import SqlAlchemyUnitOfWork
from app.presentation.http.deps.organizer_auth import RequireOrganizer

router = APIRouter(prefix="/api/v1/admin/diagnostics", tags=["admin-diagnostics"])


@router.get("")
def get_diagnostics(_session: RequireOrganizer) -> dict[str, Any]:
    with SqlAlchemyUnitOfWork() as uow:
        return collect_platform_diagnostics(uow)
