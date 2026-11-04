"""Unit: SteamID64 / profiles URL parser."""

from __future__ import annotations

import pytest

from app.domain.tournament.steam_id import (
    MSG_INVALID,
    MSG_VANITY,
    SteamIdParseError,
    parse_steam_id,
    steam_id64_or_none,
)

ID64 = "76561198000000000"


def test_empty_is_draft() -> None:
    assert parse_steam_id(None) is None
    assert parse_steam_id("") is None
    assert parse_steam_id("   ") is None
    assert steam_id64_or_none("not-a-steam-id") is None
    assert steam_id64_or_none(ID64) == ID64


def test_bare_id64() -> None:
    assert parse_steam_id(ID64) == ID64
    assert parse_steam_id(f"  {ID64}  ") == ID64


def test_profiles_url() -> None:
    assert parse_steam_id(f"https://steamcommunity.com/profiles/{ID64}") == ID64
    assert parse_steam_id(f"http://www.steamcommunity.com/profiles/{ID64}/") == ID64
    assert parse_steam_id(f"steamcommunity.com/profiles/{ID64}?xml=1") == ID64


def test_vanity_asks_for_id64() -> None:
    with pytest.raises(SteamIdParseError, match="SteamID64") as exc:
        parse_steam_id("https://steamcommunity.com/id/gaben")
    assert exc.value.code == "steam_vanity"
    assert exc.value.message == MSG_VANITY


def test_garbage_is_clear_error() -> None:
    with pytest.raises(SteamIdParseError) as exc:
        parse_steam_id("not-a-steam-id")
    assert exc.value.code == "steam_invalid"
    assert exc.value.message == MSG_INVALID


@pytest.mark.parametrize(
    "raw",
    ["12345", "7656119", "765611980000000000", "STEAM_0:1:123", "76561197000000000"],
)
def test_wrong_numbers_rejected(raw: str) -> None:
    with pytest.raises(SteamIdParseError, match="Не похоже"):
        parse_steam_id(raw)
