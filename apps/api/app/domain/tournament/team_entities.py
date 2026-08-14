"""Team and player domain entities."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime

from app.domain.tournament.branding_entities import LOGO_MAX_BYTES

MAX_TEAMS_PER_TOURNAMENT = 32
MAX_PLAYERS_PER_TEAM = 6  # 5 + coach
MAX_NAME_LEN = 64
MAX_TAG_LEN = 16
MAX_NICKNAME_LEN = 64
MAX_STEAM_ID_LEN = 32
AVATAR_MAX_BYTES = LOGO_MAX_BYTES  # F5: same cap as tournament logo
AVATAR_TYPES = frozenset({"image/png", "image/jpeg", "image/webp"})


@dataclass
class Team:
    id: str
    tournament_id: str
    name: str
    tag: str = ""

    def to_public_dict(self) -> dict:
        return {
            "id": self.id,
            "tournament_id": self.tournament_id,
            "name": self.name,
            "tag": self.tag,
        }


@dataclass
class Player:
    id: str
    team_id: str
    nickname: str
    steam_id: str | None = None
    is_coach: bool = False
    avatar_blob: bytes | None = None
    avatar_content_type: str | None = None
    steam_avatar_url: str | None = None
    steam_avatar_fetched_at: datetime | None = None
    updated_at: datetime | None = None

    def has_own_avatar(self) -> bool:
        return bool(self.avatar_blob) or bool(self.avatar_content_type)

    def has_steam_avatar(self) -> bool:
        return bool(self.steam_avatar_url)

    def has_avatar(self) -> bool:
        return self.has_own_avatar() or self.has_steam_avatar()

    def avatar_source(self) -> str:
        if self.has_own_avatar():
            return "upload"
        if self.has_steam_avatar():
            return "steam"
        return "none"

    def avatar_version(self) -> str:
        if self.has_own_avatar():
            if self.avatar_blob:
                return hashlib.sha256(self.avatar_blob).hexdigest()[:12]
            if self.updated_at is not None:
                return self.updated_at.strftime("%Y%m%d%H%M%S")
            return "1"
        if self.steam_avatar_url:
            return hashlib.sha256(self.steam_avatar_url.encode()).hexdigest()[:12]
        initial = (self.nickname or "?").strip()[:1] or "?"
        return "stub-" + hashlib.sha256(initial.encode()).hexdigest()[:8]

    def to_public_dict(self) -> dict:
        ver = self.avatar_version()
        url = f"/api/v1/players/{self.id}/avatar?v={ver}"
        return {
            "id": self.id,
            "team_id": self.team_id,
            "nickname": self.nickname,
            "steam_id": self.steam_id,
            "is_coach": self.is_coach,
            "has_avatar": self.has_avatar(),
            "has_own_avatar": self.has_own_avatar(),
            "has_steam_avatar": self.has_steam_avatar(),
            "avatar_source": self.avatar_source(),
            "avatar_content_type": self.avatar_content_type if self.has_own_avatar() else None,
            "avatar_version": ver,
            "avatar_url": url,
        }
