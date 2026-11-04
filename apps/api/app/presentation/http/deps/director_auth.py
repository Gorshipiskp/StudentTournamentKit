"""Organizer session or director invite — scene / overlay mutations."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Header, HTTPException, Path

from app.domain.identity.caps import CAP_DIRECTOR_CONTROL, CAP_JUDGE_REVIEW
from app.domain.identity.entities import InviteSession
from app.domain.identity.organizer import OrganizerSession
from app.infrastructure.persistence.unit_of_work import SqlAlchemyUnitOfWork
from app.infrastructure.security.organizer_token import parse_organizer_token
from app.infrastructure.security.session_token import parse_session_token


class DirectorAuthError(Exception):
    def __init__(self, message: str, *, status: int = 401) -> None:
        self.message = message
        self.status = status
        super().__init__(message)


def authorize_director_control(
    raw_token: str, match_id: str
) -> OrganizerSession | InviteSession:
    """Parse Bearer: organizer (any match) or director invite scoped to match_id."""
    try:
        organizer = parse_organizer_token(raw_token)
        if organizer.is_organizer():
            return organizer
    except ValueError:
        pass
    try:
        session = parse_session_token(raw_token)
    except ValueError as exc:
        raise DirectorAuthError("invalid session") from exc
    if not session.requires_match(match_id):
        raise DirectorAuthError("session not scoped to this match", status=403)
    if not session.has_cap(CAP_DIRECTOR_CONTROL):
        raise DirectorAuthError(
            f"missing capabilities: {CAP_DIRECTOR_CONTROL}",
            status=403,
        )
    return session


def get_director_or_organizer(
    match_id: Annotated[str, Path()],
    authorization: Annotated[str | None, Header()] = None,
) -> OrganizerSession | InviteSession:
    if not authorization:
        raise HTTPException(status_code=401, detail="missing Authorization bearer")
    scheme, _, value = authorization.partition(" ")
    if scheme.lower() != "bearer" or not value.strip():
        raise HTTPException(status_code=401, detail="invalid Authorization bearer")
    try:
        principal = authorize_director_control(value.strip(), match_id)
    except DirectorAuthError as exc:
        raise HTTPException(status_code=exc.status, detail=exc.message) from exc
    if isinstance(principal, InviteSession):
        with SqlAlchemyUnitOfWork() as uow:
            invite = uow.invites.get(principal.invite_id)
        if invite is None or invite.is_revoked():
            raise HTTPException(status_code=401, detail="invite revoked")
    return principal


RequireDirector = Annotated[
    OrganizerSession | InviteSession, Depends(get_director_or_organizer)
]


def authorize_server_pause(
    raw_token: str, match_id: str
) -> OrganizerSession | InviteSession:
    """Organizer, this match's director, or this match's judge. A commentator is refused."""
    try:
        return authorize_director_control(raw_token, match_id)
    except DirectorAuthError as director_error:
        try:
            session = parse_session_token(raw_token)
        except ValueError as exc:
            raise director_error from exc
        if not session.requires_match(match_id) or not session.has_cap(CAP_JUDGE_REVIEW):
            raise DirectorAuthError(
                f"missing capabilities: {CAP_JUDGE_REVIEW}",
                status=403,
            ) from director_error
        return session


def get_server_pause(
    match_id: Annotated[str, Path()],
    authorization: Annotated[str | None, Header()] = None,
) -> OrganizerSession | InviteSession:
    if not authorization:
        raise HTTPException(status_code=401, detail="missing Authorization bearer")
    scheme, _, value = authorization.partition(" ")
    if scheme.lower() != "bearer" or not value.strip():
        raise HTTPException(status_code=401, detail="invalid Authorization bearer")
    try:
        principal = authorize_server_pause(value.strip(), match_id)
    except DirectorAuthError as exc:
        raise HTTPException(status_code=exc.status, detail=exc.message) from exc
    if isinstance(principal, InviteSession):
        with SqlAlchemyUnitOfWork() as uow:
            invite = uow.invites.get(principal.invite_id)
        if invite is None or invite.is_revoked():
            raise HTTPException(status_code=401, detail="invite revoked")
    return principal


RequireServerPause = Annotated[
    OrganizerSession | InviteSession, Depends(get_server_pause)
]
