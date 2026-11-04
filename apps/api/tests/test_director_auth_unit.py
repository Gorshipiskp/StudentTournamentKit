"""Unit: organizer or director invite may change production/overlay."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from app.domain.identity.caps import CAP_DIRECTOR_CONTROL, CAP_JUDGE_REVIEW
from app.domain.identity.entities import InviteSession
from app.domain.identity.organizer import OrganizerSession
from app.infrastructure.security.organizer_token import issue_organizer_token
from app.infrastructure.security.session_token import issue_session_token
from app.presentation.http.deps.director_auth import (
    DirectorAuthError,
    authorize_director_control,
)


def test_organizer_may_control_any_match() -> None:
    token, _session = issue_organizer_token()
    got = authorize_director_control(token, "m_any")
    assert isinstance(got, OrganizerSession)
    assert got.is_organizer()


def test_director_session_scoped_to_match() -> None:
    session = InviteSession(
        invite_id="inv_d",
        match_id="m_dir",
        role="director",
        caps=frozenset({CAP_DIRECTOR_CONTROL}),
        expires_at=datetime.now(UTC) + timedelta(hours=1),
    )
    token = issue_session_token(session)
    got = authorize_director_control(token, "m_dir")
    assert isinstance(got, InviteSession)
    assert got.has_cap(CAP_DIRECTOR_CONTROL)
    with pytest.raises(DirectorAuthError) as wrong:
        authorize_director_control(token, "m_other")
    assert wrong.value.status == 403


def test_judge_cannot_control_production() -> None:
    session = InviteSession(
        invite_id="inv_j",
        match_id="m_dir",
        role="judge",
        caps=frozenset({CAP_JUDGE_REVIEW}),
        expires_at=datetime.now(UTC) + timedelta(hours=1),
    )
    token = issue_session_token(session)
    with pytest.raises(DirectorAuthError) as exc:
        authorize_director_control(token, "m_dir")
    assert exc.value.status == 403


def test_garbage_token_rejected() -> None:
    with pytest.raises(DirectorAuthError) as exc:
        authorize_director_control("not-a-token", "m_dir")
    assert exc.value.status == 401
