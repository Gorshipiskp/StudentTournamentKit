"""Unit: letter stub + serve chain upload > steam > stub."""

from __future__ import annotations

from app.domain.tournament.player_avatar import (
    letter_stub_svg,
    nickname_initial,
    resolve_avatar_serve,
)
from app.domain.tournament.team_entities import Player

STEAM_CDN = "https://avatars.steamstatic.com/abc_full.jpg"
_TINY_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00"
    b"\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _player(**kwargs) -> Player:
    base = dict(id="p1", team_id="t1", nickname="Alpha")
    base.update(kwargs)
    return Player(**base)


def test_nickname_initial() -> None:
    assert nickname_initial("alpha") == "A"
    assert nickname_initial("  ёж") == "Ё"
    assert nickname_initial("") == "?"


def test_stub_svg_contains_letter() -> None:
    svg = letter_stub_svg("Nick").decode("utf-8")
    assert "<svg" in svg
    assert ">N</text>" in svg


def test_serve_upload_then_steam_then_stub() -> None:
    own = _player(
        avatar_blob=_TINY_PNG,
        avatar_content_type="image/png",
        steam_avatar_url=STEAM_CDN,
    )
    served = resolve_avatar_serve(own)
    assert served.kind == "upload"
    assert served.body == _TINY_PNG

    steam = _player(steam_avatar_url=STEAM_CDN)
    served_s = resolve_avatar_serve(steam)
    assert served_s.kind == "steam"
    assert served_s.redirect_url == STEAM_CDN

    stub = _player()
    served_n = resolve_avatar_serve(stub)
    assert served_n.kind == "stub"
    assert served_n.media_type == "image/svg+xml"
    assert b">A</text>" in (served_n.body or b"")


def test_public_dict_always_has_platform_avatar_url() -> None:
    pub = _player().to_public_dict()
    assert pub["steam_id"] is None
    assert pub["avatar_source"] == "none"
    assert pub["avatar_url"].startswith("/api/v1/players/p1/avatar?v=")
