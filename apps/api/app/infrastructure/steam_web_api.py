"""Steam Web API: GetPlayerSummaries + ResolveVanityURL. Key never logged."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable, Protocol

from app.domain.tournament.steam_id import is_allowed_steam_avatar_url

STEAM_TIMEOUT_SEC = 4.0
SUMMARIES_URL = "https://api.steampowered.com/ISteamUser/GetPlayerSummaries/v2/"
VANITY_URL = "https://api.steampowered.com/ISteamUser/ResolveVanityURL/v1/"

MSG_STEAM_DOWN = "Steam не ответил. Своё фото можно загрузить вручную."
MSG_NO_KEY = "На сервере нет ключа Steam. Своё фото можно загрузить вручную."


class SteamApiError(Exception):
    def __init__(self, message: str, *, code: str = "steam_api") -> None:
        super().__init__(message)
        self.message = message
        self.code = code


class SteamWebClient(Protocol):
    def has_key(self) -> bool: ...

    def get_avatar_url(self, steam_id64: str) -> str | None: ...

    def resolve_vanity(self, vanity: str) -> str | None: ...


JsonGetter = Callable[[str, dict[str, str]], dict[str, Any]]


def _http_get_json(url: str, params: dict[str, str], *, timeout: float) -> dict[str, Any]:
    query = urllib.parse.urlencode(params)
    req = urllib.request.Request(f"{url}?{query}", method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read()
    except (urllib.error.URLError, TimeoutError, OSError):
        raise SteamApiError(MSG_STEAM_DOWN, code="steam_down") from None
    try:
        parsed = json.loads(body)
    except json.JSONDecodeError:
        raise SteamApiError(MSG_STEAM_DOWN, code="steam_down") from None
    if not isinstance(parsed, dict):
        raise SteamApiError(MSG_STEAM_DOWN, code="steam_down")
    return parsed


class EnvSteamWebClient:
    """Reads STEAM_WEB_API_KEY from env. Empty key = Steam calls are skipped."""

    def __init__(
        self,
        api_key: str | None,
        *,
        get_json: JsonGetter | None = None,
        timeout: float = STEAM_TIMEOUT_SEC,
    ) -> None:
        self._key = (api_key or "").strip() or None
        self._get_json = get_json
        self._timeout = timeout

    @classmethod
    def from_env(cls) -> EnvSteamWebClient:
        return cls(os.environ.get("STEAM_WEB_API_KEY"))

    def has_key(self) -> bool:
        return self._key is not None

    def get_avatar_url(self, steam_id64: str) -> str | None:
        data = self._request(SUMMARIES_URL, {"key": self._require_key(), "steamids": steam_id64})
        players = (data.get("response") or {}).get("players") or []
        if not isinstance(players, list) or not players:
            return None
        row = players[0]
        if not isinstance(row, dict):
            return None
        for field in ("avatarfull", "avatarmedium", "avatar"):
            raw = row.get(field)
            if isinstance(raw, str) and raw.startswith("https://"):
                return raw
        return None

    def resolve_vanity(self, vanity: str) -> str | None:
        data = self._request(
            VANITY_URL,
            {"key": self._require_key(), "vanityurl": vanity},
        )
        response = data.get("response") or {}
        if not isinstance(response, dict):
            return None
        if int(response.get("success") or 0) != 1:
            return None
        steamid = response.get("steamid")
        return str(steamid) if steamid else None

    def _require_key(self) -> str:
        if not self._key:
            raise SteamApiError(MSG_NO_KEY, code="steam_no_key")
        return self._key

    def _request(self, url: str, params: dict[str, str]) -> dict[str, Any]:
        getter = self._get_json
        if getter is not None:
            return getter(url, params)
        return _http_get_json(url, params, timeout=self._timeout)
