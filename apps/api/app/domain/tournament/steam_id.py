"""Normalize organizer Steam input to SteamID64 (digits only)."""

from __future__ import annotations

import re
from urllib.parse import urlparse

# Individual account in public universe: 76561197960265728 + 32-bit account id.
STEAM_ID64_MIN = 76561197960265728
STEAM_ID64_MAX = 76561197960265728 + 0xFFFFFFFF

_PROFILES_RE = re.compile(
    r"(?:https?://)?(?:www\.)?steamcommunity\.com/profiles/(\d+)",
    re.IGNORECASE,
)
_VANITY_RE = re.compile(
    r"(?:https?://)?(?:www\.)?steamcommunity\.com/id/([^/\s?#]+)",
    re.IGNORECASE,
)

MSG_INVALID = (
    "Не похоже на SteamID. Вставьте ID64 (цифры, начинается с 7656) "
    "или ссылку на профиль вида steamcommunity.com/profiles/7656…"
)
MSG_VANITY = (
    "Ссылку /id/… без ключа Steam распознать нельзя. "
    "Вставьте SteamID64 (цифры) или ссылку /profiles/7656…"
)


class SteamIdParseError(ValueError):
    def __init__(self, message: str, *, code: str) -> None:
        super().__init__(message)
        self.message = message
        self.code = code


def vanity_slug(raw: str | None) -> str | None:
    """Custom URL /id/name — or None if this is not a vanity link."""
    if raw is None:
        return None
    text = raw.strip()
    if not text:
        return None
    match = _VANITY_RE.search(text)
    if match is None:
        return None
    return match.group(1).strip() or None


def parse_steam_id(raw: str | None) -> str | None:
    """Empty → None (draft player). Else SteamID64 digits, or SteamIdParseError."""
    if raw is None:
        return None
    text = raw.strip()
    if not text:
        return None

    if _VANITY_RE.search(text):
        raise SteamIdParseError(MSG_VANITY, code="steam_vanity")

    profiles = _PROFILES_RE.search(text)
    if profiles:
        return _require_id64(profiles.group(1))

    if text.isdigit():
        return _require_id64(text)

    raise SteamIdParseError(MSG_INVALID, code="steam_invalid")


def _require_id64(digits: str) -> str:
    if len(digits) != 17 or not digits.isdigit():
        raise SteamIdParseError(MSG_INVALID, code="steam_invalid")
    value = int(digits)
    if value < STEAM_ID64_MIN or value > STEAM_ID64_MAX:
        raise SteamIdParseError(MSG_INVALID, code="steam_invalid")
    return digits


def steam_id64_or_none(raw: str | None) -> str | None:
    """SteamID64 digits, or None if empty/unrecognized (never raises)."""
    try:
        return parse_steam_id(raw)
    except SteamIdParseError:
        return None


_AVATAR_HOST_SUFFIXES = (
    ".steamstatic.com",
    ".akamaihd.net",
    ".steamcommunity.com",
)


def is_allowed_steam_avatar_url(url: str) -> bool:
    parsed = urlparse(url)
    if parsed.scheme != "https":
        return False
    host = (parsed.hostname or "").lower()
    if not host:
        return False
    if host in {"steamstatic.com", "akamaihd.net", "steamcommunity.com"}:
        return True
    return any(host.endswith(suffix) for suffix in _AVATAR_HOST_SUFFIXES)
