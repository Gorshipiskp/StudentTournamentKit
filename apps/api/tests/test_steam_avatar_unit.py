"""Unit: Steam avatar cache + F3 (own photo wins). No live Steam, no real key."""

from __future__ import annotations

import pytest

from app.application.commands.create_tournament_draft import create_tournament_draft
from app.application.commands.manage_teams import (
    TeamError,
    create_player,
    create_team,
    pull_steam_avatar,
    set_player_avatar,
)
from app.domain.tournament.steam_id import MSG_VANITY, vanity_slug
from app.infrastructure.steam_web_api import (
    MSG_NO_KEY,
    MSG_STEAM_DOWN,
    EnvSteamWebClient,
    SteamApiError,
    is_allowed_steam_avatar_url,
)

ID64 = "76561198000000000"
STEAM_CDN = "https://avatars.steamstatic.com/abc_full.jpg"
_TINY_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00"
    b"\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
)


class FakeSteam:
    def __init__(
        self,
        *,
        keyed: bool = True,
        avatars: dict[str, str] | None = None,
        vanities: dict[str, str] | None = None,
        down: bool = False,
    ) -> None:
        self._keyed = keyed
        self.avatars = avatars or {}
        self.vanities = vanities or {}
        self.down = down
        self.summary_calls = 0

    def has_key(self) -> bool:
        return self._keyed

    def get_avatar_url(self, steam_id64: str) -> str | None:
        self.summary_calls += 1
        if self.down:
            raise SteamApiError(MSG_STEAM_DOWN, code="steam_down")
        return self.avatars.get(steam_id64)

    def resolve_vanity(self, vanity: str) -> str | None:
        if self.down:
            raise SteamApiError(MSG_STEAM_DOWN, code="steam_down")
        return self.vanities.get(vanity)


def _team():
    from tests.fakes import InMemoryUnitOfWork

    uow = InMemoryUnitOfWork()
    tid = create_tournament_draft(uow, name="Cup")["tournament_id"]
    team = create_team(uow, tournament_id=tid, name="Alpha")
    return uow, tid, team.id


def test_vanity_slug() -> None:
    assert vanity_slug("https://steamcommunity.com/id/gaben") == "gaben"
    assert vanity_slug(ID64) is None


def test_summaries_mock_no_live_http() -> None:
    def get_json(url: str, params: dict[str, str]) -> dict:
        assert "key" in params
        assert params["steamids"] == ID64
        return {"response": {"players": [{"avatarfull": STEAM_CDN}]}}

    client = EnvSteamWebClient("test-not-a-secret", get_json=get_json)
    assert client.has_key()
    assert client.get_avatar_url(ID64) == STEAM_CDN


def test_no_key_skips_and_pull_is_honest() -> None:
    uow, tid, team_id = _team()
    client = FakeSteam(keyed=False)
    p = create_player(
        uow,
        tournament_id=tid,
        team_id=team_id,
        nickname="n1",
        steam_id=ID64,
        steam=client,
    )
    assert p.steam_id == ID64
    assert p.steam_avatar_url is None
    pub = p.to_public_dict()
    assert pub["avatar_source"] == "none"
    assert pub["avatar_url"] == f"/api/v1/players/{p.id}/avatar?v={pub['avatar_version']}"
    with pytest.raises(TeamError, match="нет ключа") as exc:
        pull_steam_avatar(uow, player_id=p.id, steam=client)
    assert exc.value.code == "steam_no_key"
    assert MSG_NO_KEY in str(exc.value)


def test_fetch_caches_url_platform_avatar_url() -> None:
    uow, tid, team_id = _team()
    client = FakeSteam(avatars={ID64: STEAM_CDN})
    p = create_player(
        uow,
        tournament_id=tid,
        team_id=team_id,
        nickname="n1",
        steam_id=ID64,
        steam=client,
    )
    pub = p.to_public_dict()
    assert pub["has_steam_avatar"] is True
    assert pub["has_own_avatar"] is False
    assert pub["avatar_source"] == "steam"
    assert pub["avatar_url"] == f"/api/v1/players/{p.id}/avatar?v={pub['avatar_version']}"
    assert STEAM_CDN not in (pub["avatar_url"] or "")


def test_own_photo_not_replaced_by_steam() -> None:
    uow, tid, team_id = _team()
    client = FakeSteam(avatars={ID64: STEAM_CDN})
    p = create_player(
        uow, tournament_id=tid, team_id=team_id, nickname="n1", steam_id=ID64, steam=client
    )
    set_player_avatar(uow, player_id=p.id, data=_TINY_PNG, content_type="image/png")
    pulled = pull_steam_avatar(uow, player_id=p.id, steam=client)
    assert pulled.avatar_blob == _TINY_PNG
    assert pulled.steam_avatar_url == STEAM_CDN
    pub = pulled.to_public_dict()
    assert pub["avatar_source"] == "upload"
    assert pub["has_own_avatar"] is True


def test_steam_down_does_not_block_save() -> None:
    uow, tid, team_id = _team()
    client = FakeSteam(avatars={ID64: STEAM_CDN}, down=True)
    p = create_player(
        uow, tournament_id=tid, team_id=team_id, nickname="n1", steam_id=ID64, steam=client
    )
    assert p.steam_id == ID64
    assert p.steam_avatar_url is None
    with pytest.raises(TeamError, match="не ответил"):
        pull_steam_avatar(uow, player_id=p.id, steam=client)


def test_vanity_resolves_with_key() -> None:
    uow, tid, team_id = _team()
    client = FakeSteam(vanities={"gaben": ID64}, avatars={ID64: STEAM_CDN})
    p = create_player(
        uow,
        tournament_id=tid,
        team_id=team_id,
        nickname="n1",
        steam_id="https://steamcommunity.com/id/gaben",
        steam=client,
    )
    assert p.steam_id == ID64
    assert p.steam_avatar_url == STEAM_CDN


def test_vanity_without_key_still_asks_id64() -> None:
    uow, tid, team_id = _team()
    with pytest.raises(TeamError) as exc:
        create_player(
            uow,
            tournament_id=tid,
            team_id=team_id,
            nickname="n1",
            steam_id="https://steamcommunity.com/id/gaben",
            steam=FakeSteam(keyed=False),
        )
    assert exc.value.message == MSG_VANITY


def test_avatar_url_host_allowlist() -> None:
    assert is_allowed_steam_avatar_url(STEAM_CDN)
    assert not is_allowed_steam_avatar_url("https://evil.example/x.jpg")
    assert not is_allowed_steam_avatar_url("http://avatars.steamstatic.com/x.jpg")
