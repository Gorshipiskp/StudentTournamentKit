"""How to serve a player picture: own photo > Steam > letter stub (F3)."""

from __future__ import annotations

import html
from dataclasses import dataclass

from app.domain.tournament.steam_id import is_allowed_steam_avatar_url
from app.domain.tournament.team_entities import Player


@dataclass(frozen=True)
class AvatarServe:
    kind: str  # upload | steam | stub
    body: bytes | None = None
    media_type: str | None = None
    redirect_url: str | None = None


def nickname_initial(nickname: str | None) -> str:
    text = (nickname or "").strip()
    if not text:
        return "?"
    return text[0].upper()


def letter_stub_svg(nickname: str | None) -> bytes:
    letter = html.escape(nickname_initial(nickname), quote=True)
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64">'
        '<rect width="64" height="64" rx="8" fill="#2a2d33"/>'
        '<text x="32" y="42" text-anchor="middle" '
        'font-family="system-ui,Segoe UI,sans-serif" font-size="28" font-weight="600" '
        f'fill="#e8e4dc">{letter}</text></svg>'
    )
    return svg.encode("utf-8")


def resolve_avatar_serve(player: Player) -> AvatarServe:
    if player.avatar_blob:
        return AvatarServe(
            kind="upload",
            body=player.avatar_blob,
            media_type=player.avatar_content_type or "image/png",
        )
    steam_url = player.steam_avatar_url
    if steam_url and is_allowed_steam_avatar_url(steam_url):
        return AvatarServe(kind="steam", redirect_url=steam_url)
    return AvatarServe(
        kind="stub",
        body=letter_stub_svg(player.nickname),
        media_type="image/svg+xml",
    )
