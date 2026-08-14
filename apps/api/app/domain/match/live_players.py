"""Normalize game snapshot/heartbeat players onto Match (CONTRACT players[])."""

from __future__ import annotations

from typing import Any

from app.domain.match.entities import Match


def _as_int(value: Any, default: int = 0) -> int:
    if isinstance(value, bool):
        return default
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def normalize_live_player(raw: Any) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    name = str(raw.get("name") or raw.get("nickname") or "").strip()
    if not name:
        return None
    side = raw.get("side")
    if side not in {"team_a", "team_b"}:
        return None
    nades_raw = raw.get("nades")
    nades = (
        [str(n) for n in nades_raw if isinstance(n, str) and n]
        if isinstance(nades_raw, list)
        else []
    )
    steam = raw.get("steam_id")
    steam_id = str(steam).strip() if isinstance(steam, (str, int)) and str(steam).strip() else None
    if steam_id == "0":
        steam_id = None
    weapon = raw.get("weapon")
    return {
        "steam_id": steam_id,
        "name": name,
        "side": side,
        "hp": max(0, _as_int(raw.get("hp"))),
        "armor": max(0, _as_int(raw.get("armor"))),
        "helmet": bool(raw.get("helmet")),
        "money": max(0, _as_int(raw.get("money"))),
        "weapon": str(weapon).strip() if isinstance(weapon, str) else "",
        "nades": nades,
        "alive": True if raw.get("alive") is None else bool(raw.get("alive")),
    }


def apply_live_players(match: Match, players: Any) -> bool:
    """Replace match.live_players from snapshot/event payload. Unknown type = no-op."""
    if not isinstance(players, list):
        return False
    normalized = [p for p in (normalize_live_player(row) for row in players) if p is not None]
    current = list(match.live_players or [])
    if normalized == current:
        return False
    match.live_players = normalized
    return True
