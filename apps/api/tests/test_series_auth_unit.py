"""Who may press the duel card. Judge undo does not need a database here."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from fastapi import HTTPException

from app.domain.identity.caps import caps_for_role
from app.domain.identity.entities import InviteSession
from app.domain.identity.organizer import OrganizerSession
from app.infrastructure.security.organizer_token import issue_organizer_token
from app.infrastructure.security.session_token import issue_session_token
from app.presentation.http.routers.matches import authorize_series_writer


def _invite(role: str, match_id: str = "m_duel") -> str:
    session = InviteSession(
        invite_id=f"inv_{role}",
        match_id=match_id,
        role=role,
        caps=caps_for_role(role),
        expires_at=datetime.now(UTC) + timedelta(hours=1),
    )
    return issue_session_token(session)


def test_organizer_may_start_a_map() -> None:
    token, _session = issue_organizer_token()
    got = authorize_series_writer(f"Bearer {token}", "m_any", "start")
    assert isinstance(got, OrganizerSession)


@pytest.mark.parametrize(
    "action",
    ["open", "round", "history", "arm", "bench", "skip", "ban", "start", "finish", "ot", "show_map"],
)
def test_judge_cannot_run_the_duel(action: str) -> None:
    with pytest.raises(HTTPException) as exc:
        authorize_series_writer(f"Bearer {_invite('judge')}", "m_duel", action)
    assert exc.value.status_code == 403


def test_commentator_cannot_undo_a_round() -> None:
    with pytest.raises(HTTPException) as exc:
        authorize_series_writer(f"Bearer {_invite('commentator')}", "m_duel", "void")
    assert exc.value.status_code == 403


def test_broken_login_is_not_a_missing_judge_right() -> None:
    with pytest.raises(HTTPException) as exc:
        authorize_series_writer("Bearer not-a-token", "m_duel", "start")
    assert exc.value.status_code == 401


def test_missing_bearer_is_refused() -> None:
    with pytest.raises(HTTPException) as exc:
        authorize_series_writer(None, "m_duel", "round")
    assert exc.value.status_code == 401


def test_director_of_another_match_cannot_start() -> None:
    with pytest.raises(HTTPException) as exc:
        authorize_series_writer(f"Bearer {_invite('director', 'm_other')}", "m_duel", "start")
    assert exc.value.status_code == 403
