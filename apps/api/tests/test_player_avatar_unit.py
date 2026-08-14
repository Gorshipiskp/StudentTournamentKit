"""Unit: player own-photo upload (TZ013 P2)."""

from __future__ import annotations

import pytest

from app.application.commands.create_tournament_draft import create_tournament_draft
from app.application.commands.manage_teams import (
    TeamError,
    clear_player_avatar,
    create_player,
    create_team,
    set_player_avatar,
)
from app.domain.tournament.team_entities import AVATAR_MAX_BYTES
from tests.fakes import InMemoryUnitOfWork

_TINY_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00"
    b"\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _player() -> tuple[InMemoryUnitOfWork, str]:
    uow = InMemoryUnitOfWork()
    tid = create_tournament_draft(uow, name="Cup")["tournament_id"]
    team = create_team(uow, tournament_id=tid, name="Alpha")
    player = create_player(uow, tournament_id=tid, team_id=team.id, nickname="n1")
    return uow, player.id


def test_set_avatar_then_public_url() -> None:
    uow, pid = _player()
    updated = set_player_avatar(
        uow, player_id=pid, data=_TINY_PNG, content_type="image/png"
    )
    pub = updated.to_public_dict()
    assert pub["has_avatar"] is True
    assert pub["avatar_content_type"] == "image/png"
    assert pub["avatar_url"] == f"/api/v1/players/{pid}/avatar?v={pub['avatar_version']}"
    assert updated.avatar_blob == _TINY_PNG


def test_avatar_too_large_rejected() -> None:
    uow, pid = _player()
    with pytest.raises(TeamError, match="2 МБ") as exc:
        set_player_avatar(
            uow,
            player_id=pid,
            data=b"x" * (AVATAR_MAX_BYTES + 1),
            content_type="image/png",
        )
    assert exc.value.code == "avatar_too_large"
    assert uow.players.get(pid).avatar_blob is None


def test_avatar_bad_type_and_empty() -> None:
    uow, pid = _player()
    with pytest.raises(TeamError, match="jpeg, png или webp") as bad:
        set_player_avatar(uow, player_id=pid, data=_TINY_PNG, content_type="image/gif")
    assert bad.value.code == "avatar_bad_type"
    with pytest.raises(TeamError, match="пустой") as empty:
        set_player_avatar(uow, player_id=pid, data=b"", content_type="image/png")
    assert empty.value.code == "avatar_empty"


def test_clear_avatar() -> None:
    uow, pid = _player()
    set_player_avatar(uow, player_id=pid, data=_TINY_PNG, content_type="image/jpeg")
    cleared = clear_player_avatar(uow, player_id=pid)
    pub = cleared.to_public_dict()
    assert pub["has_avatar"] is False
    assert pub["avatar_source"] == "none"
    assert pub["avatar_url"] == f"/api/v1/players/{pid}/avatar?v={pub['avatar_version']}"
    assert cleared.avatar_blob is None
