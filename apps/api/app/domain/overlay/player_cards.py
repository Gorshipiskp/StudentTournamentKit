"""Stitch CS2 snapshot players to Platform nick + avatar (TZ015 F2)."""

from __future__ import annotations

from typing import Any

from app.domain.tournament.steam_id import SteamIdParseError, parse_steam_id
from app.domain.tournament.team_entities import Player

MAX_CARDS_PER_SIDE = 5


def _id64(raw: str | None) -> str | None:
    if raw is None:
        return None
    try:
        return parse_steam_id(str(raw))
    except SteamIdParseError:
        digits = "".join(ch for ch in str(raw) if ch.isdigit())
        return digits if len(digits) == 17 else None


def platform_players_by_steam(players: list[Player]) -> dict[str, Player]:
    out: dict[str, Player] = {}
    for player in players:
        key = _id64(player.steam_id)
        if key:
            out[key] = player
    return out


def stitch_one(raw: dict[str, Any], by_steam: dict[str, Player]) -> dict[str, Any] | None:
    side = raw.get("side")
    if side not in {"team_a", "team_b"}:
        return None
    server_name = str(raw.get("name") or "").strip()
    key = _id64(raw.get("steam_id") if isinstance(raw.get("steam_id"), str) else None)
    platform = by_steam.get(key) if key else None
    if platform is not None:
        pub = platform.to_public_dict()
        nickname = str(pub.get("nickname") or server_name).strip() or server_name
        avatar_url = pub.get("avatar_url")
    else:
        nickname = server_name
        avatar_url = None
    if not nickname:
        return None
    nades = raw.get("nades") if isinstance(raw.get("nades"), list) else []
    return {
        "steam_id": key or raw.get("steam_id"),
        "nickname": nickname,
        "avatar_url": avatar_url,
        "side": side,
        "hp": int(raw.get("hp") or 0),
        "armor": int(raw.get("armor") or 0),
        "helmet": bool(raw.get("helmet")),
        "money": int(raw.get("money") or 0),
        "weapon": str(raw.get("weapon") or ""),
        "nades": [str(n) for n in nades if isinstance(n, str) and n],
        "alive": True if raw.get("alive") is None else bool(raw.get("alive")),
    }


def stitch_player_cards(
    live_players: list[dict[str, Any]] | None,
    by_steam: dict[str, Player],
) -> dict[str, list[dict[str, Any]]] | None:
    """None = omit overlay field (no fake five zeros)."""
    if not live_players:
        return None
    team_a: list[dict[str, Any]] = []
    team_b: list[dict[str, Any]] = []
    for raw in live_players:
        if not isinstance(raw, dict):
            continue
        card = stitch_one(raw, by_steam)
        if card is None:
            continue
        bucket = team_a if card["side"] == "team_a" else team_b
        if len(bucket) < MAX_CARDS_PER_SIDE:
            bucket.append(card)
    if not team_a and not team_b:
        return None
    return {"team_a": team_a, "team_b": team_b}


PLAYER_CARD_MODES = frozenset({"hidden", "auto", "always"})
DEFAULT_PLAYER_CARDS_MODE = "auto"
AUTO_VISIBLE_PHASES = frozenset({"buy", "freeze"})


def resolve_player_cards_mode(overrides: dict[str, Any] | None) -> str:
    raw = (overrides or {}).get("player_cards_mode")
    if raw in PLAYER_CARD_MODES:
        return str(raw)
    return DEFAULT_PLAYER_CARDS_MODE


def player_cards_visible(mode: str, phase: str | None) -> bool:
    """F4 hidden wins; F5 auto = buy/freeze only; always ignores phase."""
    if mode == "hidden":
        return False
    if mode == "always":
        return True
    return (phase or "") in AUTO_VISIBLE_PHASES


def overlay_player_cards_block(
    slots: dict[str, Any] | None,
    mode: str,
) -> dict[str, Any]:
    return {
        "mode": mode if mode in PLAYER_CARD_MODES else DEFAULT_PLAYER_CARDS_MODE,
        "team_a": list((slots or {}).get("team_a") or []),
        "team_b": list((slots or {}).get("team_b") or []),
    }
