"""Resolved match roster + extras: who the server would let in (SteamID64 only)."""

from __future__ import annotations

from typing import Any
from uuid import uuid4

from app.application.unit_of_work import UnitOfWork
from app.domain.match.game_command import TYPE_ALLOWLIST
from app.domain.tournament.steam_id import SteamIdParseError, parse_steam_id
from app.infrastructure.adapters.cs2.command_client import (
    GameCommandTransport,
    HttpGameCommandTransport,
)

EXTRA_TEAM_NAME = "спек / админ"
REASON_NO_STEAM = "нет Steam — не пустим"


class AllowlistError(Exception):
    def __init__(self, message: str, *, code: str) -> None:
        super().__init__(message)
        self.message = message
        self.code = code


def extras_of(match: Any) -> list[dict[str, str]]:
    raw = getattr(match, "allowlist_extra", None) or []
    if not isinstance(raw, list):
        return []
    out: list[dict[str, str]] = []
    for item in raw:
        if isinstance(item, str) and item.strip():
            out.append({"steam_id": item.strip(), "label": "спек"})
        elif isinstance(item, dict) and item.get("steam_id"):
            sid = str(item["steam_id"]).strip()
            if not sid:
                continue
            label = str(item.get("label") or "спек").strip() or "спек"
            out.append({"steam_id": sid, "label": label})
    return out


def record_allowlist_status(
    match: Any,
    *,
    ack_status: str | None,
    error: str | None,
    count: int,
) -> None:
    match.allowlist_status = {
        "ack_status": ack_status,
        "error": error,
        "count": count,
    }


def server_status_public(match: Any) -> dict[str, Any]:
    raw = getattr(match, "allowlist_status", None) or {}
    if not isinstance(raw, dict) or not raw:
        return {
            "kind": "none",
            "text": "На сервер ещё не отправляли",
            "count": None,
            "error": None,
        }
    ack = raw.get("ack_status")
    err = raw.get("error") if isinstance(raw.get("error"), str) else None
    count = raw.get("count")
    n = count if isinstance(count, int) else None
    if ack == "confirmed":
        shown = n if n is not None else 0
        return {
            "kind": "ok",
            "text": f"На сервере {shown} человек",
            "count": shown,
            "error": None,
        }
    if ack == "accepted":
        return {
            "kind": "sent",
            "text": "Отправлено, сервер ещё не подтвердил",
            "count": n,
            "error": None,
        }
    return {
        "kind": "error",
        "text": "Сервер не отвечает",
        "count": n,
        "error": err,
    }


def collect_allowlist_steam_ids(uow: UnitOfWork, *, match_id: str) -> list[str]:
    """Roster SteamID64 + extras. Players without Steam are omitted (F1)."""
    body = get_match_join_list(uow, match_id=match_id)
    return list(body["steam_ids"])


def get_match_join_list(uow: UnitOfWork, *, match_id: str) -> dict[str, Any]:
    match = uow.matches.get(match_id)
    if match is None:
        raise KeyError(f"match not found: {match_id}")

    node = None
    for candidate in uow.bracket_nodes.list_for_tournament(match.tournament_id):
        if candidate.match_id == match.id:
            node = candidate
            break

    team_ids: list[str] = []
    if node is not None:
        if node.team_a_id:
            team_ids.append(node.team_a_id)
        if node.team_b_id:
            team_ids.append(node.team_b_id)

    items: list[dict[str, Any]] = []
    steam_ids: list[str] = []
    seen: set[str] = set()
    for team_id in team_ids:
        team = uow.teams.get(team_id)
        team_name = team.name if team is not None else ""
        for player in uow.players.list_for_team(team_id):
            allowed = bool(player.steam_id)
            items.append(
                {
                    "player_id": player.id,
                    "nickname": player.nickname,
                    "team_id": team_id,
                    "team_name": team_name,
                    "steam_id": player.steam_id,
                    "allowed": allowed,
                    "reason": None if allowed else REASON_NO_STEAM,
                    "extra": False,
                }
            )
            if player.steam_id and player.steam_id not in seen:
                seen.add(player.steam_id)
                steam_ids.append(player.steam_id)

    for extra in extras_of(match):
        sid = extra["steam_id"]
        items.append(
            {
                "player_id": f"extra:{sid}",
                "nickname": extra["label"],
                "team_id": "",
                "team_name": EXTRA_TEAM_NAME,
                "steam_id": sid,
                "allowed": True,
                "reason": None,
                "extra": True,
            }
        )
        if sid not in seen:
            seen.add(sid)
            steam_ids.append(sid)

    return {
        "match_id": match.id,
        "items": items,
        "steam_ids": steam_ids,
        "empty_live_warning": len(steam_ids) == 0,
        "server": server_status_public(match),
    }


def add_allowlist_extra(
    uow: UnitOfWork,
    *,
    match_id: str,
    steam_raw: str,
    label: str | None = None,
) -> dict[str, Any]:
    match = uow.matches.get(match_id)
    if match is None:
        raise KeyError(f"match not found: {match_id}")
    try:
        sid = parse_steam_id(steam_raw)
    except SteamIdParseError as exc:
        raise AllowlistError(exc.message, code=exc.code) from exc
    if not sid:
        raise AllowlistError("Нужен SteamID спека или админа", code="steam_required")

    current = extras_of(match)
    if any(row["steam_id"] == sid for row in current):
        raise AllowlistError("Этот SteamID уже в списке спека", code="steam_duplicate")

    note = (label or "спек").strip() or "спек"
    current.append({"steam_id": sid, "label": note})
    match.allowlist_extra = current
    uow.matches.save(match)
    uow.commit()
    return get_match_join_list(uow, match_id=match_id)


def apply_match_allowlist(
    uow: UnitOfWork,
    *,
    match_id: str,
    transport: GameCommandTransport | None = None,
    correlation_id: str | None = None,
) -> dict[str, Any]:
    match = uow.matches.get(match_id)
    if match is None:
        raise KeyError(f"match not found: {match_id}")
    if not match.game_endpoint_url:
        raise AllowlistError(
            "Нет адреса игрового сервера — сначала запусти матч на локальном сервере",
            code="no_endpoint",
        )
    steam_ids = collect_allowlist_steam_ids(uow, match_id=match_id)
    client = transport or HttpGameCommandTransport()
    ack = client.send(
        endpoint_base=match.game_endpoint_url,
        command_id=str(uuid4()),
        command_type=TYPE_ALLOWLIST,
        match_id=match.id,
        server_id=match.game_server_id,
        payload={"steam_ids": steam_ids},
        correlation_id=correlation_id,
    )
    record_allowlist_status(
        match,
        ack_status=ack.ack_status,
        error=ack.error,
        count=len(steam_ids),
    )
    uow.matches.save(match)
    uow.commit()
    return {
        "match_id": match.id,
        "steam_ids": steam_ids,
        "count": len(steam_ids),
        "ack_status": ack.ack_status,
        "error": ack.error,
        "server": server_status_public(match),
    }
