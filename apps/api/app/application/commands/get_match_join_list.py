"""Resolved match roster + extras: who the server would let in (SteamID64 only)."""

from __future__ import annotations

from typing import Any
from uuid import uuid4

from app.application.unit_of_work import UnitOfWork
from app.domain.match.game_command import TYPE_ALLOWLIST
from app.domain.tournament.steam_id import SteamIdParseError, parse_steam_id, steam_id64_or_none
from app.infrastructure.adapters.cs2.command_client import (
    GameCommandTransport,
    HttpGameCommandTransport,
)
from app.infrastructure.adapters.cs2.hmac_util import resolve_webhook_secret

EXTRA_TEAM_NAME = "спек / админ"
STAFF_TEAM_NAME = "персонал"
REASON_NO_STEAM = "нет Steam — не пустим"
REASON_COACH = "тренер — на сервер через персонал"
STAFF_SETTINGS_KEY = "staff"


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
    """Players of the door teams, staff, and guests. Coaches and missing Steam are omitted."""
    body = get_match_join_list(uow, match_id=match_id)
    return list(body["steam_ids"])


def staff_of(tournament: Any) -> list[dict[str, str]]:
    raw = getattr(tournament, "settings_json", None) or {}
    if not isinstance(raw, dict):
        return []
    rows = raw.get(STAFF_SETTINGS_KEY)
    if not isinstance(rows, list):
        return []
    out: list[dict[str, str]] = []
    for item in rows:
        if not isinstance(item, dict) or not item.get("steam_id"):
            continue
        sid = str(item["steam_id"]).strip()
        if not sid:
            continue
        label = str(item.get("label") or "персонал").strip() or "персонал"
        out.append({"steam_id": sid, "label": label})
    return out


def _pair_ids(match: Any) -> set[str] | None:
    raw = getattr(match, "door_pair", None)
    if not isinstance(raw, list) or len(raw) != 2:
        return None
    ids = {str(item).strip() for item in raw}
    if len(ids) != 2 or "" in ids:
        return None
    return ids


def named_pair_steams(uow: UnitOfWork, match: Any) -> set[str] | None:
    """Steam IDs of the confirmed duel pair. None means the door is still wide."""
    ids = _pair_ids(match)
    if ids is None:
        return None
    found: set[str] = set()
    for player_id in ids:
        player = uow.players.get(player_id)
        sid = steam_id64_or_none(player.steam_id) if player is not None else None
        if sid:
            found.add(sid)
    return found


def chosen_team_ids(match: Any) -> list[str] | None:
    raw = getattr(match, "door_teams", None)
    if not isinstance(raw, list) or len(raw) != 2:
        return None
    ids = [str(item).strip() for item in raw]
    if not ids[0] or not ids[1] or ids[0] == ids[1]:
        return None
    return ids


def _bracket_team_ids(uow: UnitOfWork, match: Any) -> list[str]:
    node = None
    for candidate in uow.bracket_nodes.list_for_tournament(match.tournament_id):
        if candidate.match_id == match.id:
            node = candidate
            break
    team_ids: list[str] = []
    if node is None:
        return team_ids
    if node.team_a_id:
        team_ids.append(node.team_a_id)
    if node.team_b_id and node.team_b_id not in team_ids:
        team_ids.append(node.team_b_id)
    return team_ids


def _remember_steam(steam_ids: list[str], seen: set[str], sid64: str | None) -> None:
    if sid64 and sid64 not in seen:
        seen.add(sid64)
        steam_ids.append(sid64)


def get_match_join_list(uow: UnitOfWork, *, match_id: str) -> dict[str, Any]:
    match = uow.matches.get(match_id)
    if match is None:
        raise KeyError(f"match not found: {match_id}")
    tournament = uow.tournaments.get(match.tournament_id)

    chosen = chosen_team_ids(match)
    missing: list[str] = []
    if chosen is not None:
        team_ids = list(chosen)
        for team_id in chosen:
            if uow.teams.get(team_id) is None:
                missing.append(team_id)
        source = "chosen"
    else:
        team_ids = _bracket_team_ids(uow, match)
        source = "bracket"

    pair_ids = _pair_ids(match)
    narrow = pair_ids is not None
    items: list[dict[str, Any]] = []
    steam_ids: list[str] = []
    seen: set[str] = set()
    roster_steams: set[str] = set()
    pair_steams: set[str] = set()
    for team_id in team_ids:
        team = uow.teams.get(team_id)
        team_name = team.name if team is not None else ""
        if team is None:
            continue
        for player in uow.players.list_for_team(team_id):
            sid64 = steam_id64_or_none(player.steam_id)
            if sid64 and not player.is_coach:
                roster_steams.add(sid64)
            if player.is_coach:
                allowed = False
                reason: str | None = REASON_COACH
            elif not player.steam_id:
                allowed = False
                reason = REASON_NO_STEAM
            elif sid64 is None:
                allowed = False
                reason = "не похоже на SteamID"
            elif narrow and player.id not in pair_ids:
                allowed = False
                reason = "не в этой дуэли"
            else:
                allowed = True
                reason = None
            if allowed and sid64 and pair_ids is not None and player.id in pair_ids:
                pair_steams.add(sid64)
            items.append(
                {
                    "player_id": player.id,
                    "nickname": player.nickname,
                    "team_id": team_id,
                    "team_name": team_name,
                    "steam_id": sid64 or player.steam_id,
                    "allowed": allowed,
                    "reason": reason,
                    "extra": False,
                    "role": "coach" if player.is_coach else "player",
                }
            )
            if allowed:
                _remember_steam(steam_ids, seen, sid64)

    for row in staff_of(tournament) if tournament is not None else []:
        sid64 = steam_id64_or_none(row["steam_id"])
        items.append(
            {
                "player_id": f"staff:{row['steam_id']}",
                "nickname": row["label"],
                "team_id": "",
                "team_name": STAFF_TEAM_NAME,
                "steam_id": sid64 or row["steam_id"],
                "allowed": sid64 is not None,
                "reason": None if sid64 is not None else "не похоже на SteamID",
                "extra": False,
                "role": "staff",
            }
        )
        _remember_steam(steam_ids, seen, sid64)

    for extra in extras_of(match):
        sid = extra["steam_id"]
        sid64 = steam_id64_or_none(sid)
        if narrow and sid64 and sid64 in roster_steams and sid64 not in pair_steams:
            extra_allowed = False
            extra_reason: str | None = "игрок команды не в дуэли"
        elif sid64 is None:
            extra_allowed = False
            extra_reason = "не похоже на SteamID"
        else:
            extra_allowed = True
            extra_reason = None
        items.append(
            {
                "player_id": f"extra:{sid}",
                "nickname": extra["label"],
                "team_id": "",
                "team_name": EXTRA_TEAM_NAME,
                "steam_id": sid64 or sid,
                "allowed": extra_allowed,
                "reason": extra_reason,
                "extra": True,
                "role": "guest",
            }
        )
        _remember_steam(steam_ids, seen, sid64)

    kicked = _kicked_ids(match)
    if kicked:
        blocked = set(kicked)
        steam_ids = [sid for sid in steam_ids if sid not in blocked]
        for item in items:
            sid = steam_id64_or_none(str(item.get("steam_id") or "") or None)
            if sid and sid in blocked and item.get("allowed"):
                item["allowed"] = False
                item["reason"] = "убран с этого матча"

    teams = [
        {"id": team.id, "name": team.name}
        for team in uow.teams.list_for_tournament(match.tournament_id)
    ]
    return {
        "match_id": match.id,
        "items": items,
        "steam_ids": steam_ids,
        "empty_live_warning": len(steam_ids) == 0,
        "server": server_status_public(match),
        "door": {
            "source": source,
            "team_ids": team_ids,
            "missing": missing,
            "duel": match.door_duel if match.door_duel in {1, 2, 3} else None,
            "narrow": narrow,
            "player_ids": list(pair_ids or []),
        },
        "teams": teams,
        "staff": staff_of(tournament) if tournament is not None else [],
        "live": _live_humans(match, set(kicked)),
        "kicked": kicked,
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


def _load_match_tournament(uow: UnitOfWork, match_id: str) -> tuple[Any, Any]:
    match = uow.matches.get(match_id)
    if match is None:
        raise KeyError(f"match not found: {match_id}")
    tournament = uow.tournaments.get(match.tournament_id)
    if tournament is None:
        raise KeyError(f"tournament not found: {match.tournament_id}")
    return match, tournament


def add_tournament_staff(
    uow: UnitOfWork,
    *,
    match_id: str,
    steam_raw: str,
    label: str | None = None,
) -> dict[str, Any]:
    """Remember a staff Steam ID. Does not send the door to the server."""
    _match, tournament = _load_match_tournament(uow, match_id)
    try:
        sid = parse_steam_id(steam_raw)
    except SteamIdParseError as exc:
        raise AllowlistError(exc.message, code=exc.code) from exc
    if not sid:
        raise AllowlistError("Нужен SteamID персонала", code="steam_required")
    current = staff_of(tournament)
    if any(row["steam_id"] == sid for row in current):
        raise AllowlistError("Этот SteamID уже в персонале", code="steam_duplicate")
    note = (label or "персонал").strip() or "персонал"
    current.append({"steam_id": sid, "label": note[:64]})
    settings = dict(tournament.settings_json)
    settings[STAFF_SETTINGS_KEY] = current
    tournament.settings_json = settings
    uow.tournaments.save(tournament)
    uow.commit()
    return get_match_join_list(uow, match_id=match_id)


def remove_tournament_staff(
    uow: UnitOfWork,
    *,
    match_id: str,
    steam_raw: str,
) -> dict[str, Any]:
    """Drop a staff Steam ID. Does not send the door to the server."""
    _match, tournament = _load_match_tournament(uow, match_id)
    try:
        sid = parse_steam_id(steam_raw)
    except SteamIdParseError as exc:
        raise AllowlistError(exc.message, code=exc.code) from exc
    current = staff_of(tournament)
    kept = [row for row in current if row["steam_id"] != sid]
    if len(kept) == len(current):
        raise AllowlistError("Нет такого номера в персонале", code="steam_missing")
    settings = dict(tournament.settings_json)
    settings[STAFF_SETTINGS_KEY] = kept
    tournament.settings_json = settings
    uow.tournaments.save(tournament)
    uow.commit()
    return get_match_join_list(uow, match_id=match_id)


def choose_door_teams(
    uow: UnitOfWork,
    *,
    match_id: str,
    team_a_id: str,
    team_b_id: str,
    transport: GameCommandTransport | None = None,
    correlation_id: str | None = None,
) -> dict[str, Any]:
    """Confirm the two teams. Sends the door only when the server is known and the list is not empty."""
    match, _tournament = _load_match_tournament(uow, match_id)
    if _pair_ids(match) is not None:
        raise AllowlistError("Сначала снимите пару.", code="pair")
    series = match.series if isinstance(match.series, dict) else None
    if series is not None and series.get("phase") == "map":
        raise AllowlistError("Пока идёт карта, команды не меняем.", code="map_live")
    left = (team_a_id or "").strip()
    right = (team_b_id or "").strip()
    if not left or not right or left == right:
        raise AllowlistError("Нужны две разные команды.", code="teams")
    for team_id in (left, right):
        team = uow.teams.get(team_id)
        if team is None:
            raise AllowlistError("Команда не найдена.", code="team_missing")
        if team.tournament_id != match.tournament_id:
            raise AllowlistError("Команда не из этого турнира.", code="team_tournament")
    match.door_teams = [left, right]
    uow.matches.save(match)
    uow.commit()
    steam_ids = collect_allowlist_steam_ids(uow, match_id=match_id)
    fresh = uow.matches.get(match_id)
    if fresh is not None and fresh.game_endpoint_url and steam_ids:
        sent = apply_match_allowlist(
            uow,
            match_id=match_id,
            transport=transport,
            correlation_id=correlation_id,
        )
        body = get_match_join_list(uow, match_id=match_id)
        body["ack_status"] = sent["ack_status"]
        body["error"] = sent["error"]
        return body
    return get_match_join_list(uow, match_id=match_id)


def select_duel_number(uow: UnitOfWork, *, match_id: str, duel: int) -> dict[str, Any]:
    """Choose where rounds will be written. Does not change who the server lets in."""
    from app.domain.match.series import SeriesError, assign_duel

    match, _tournament = _load_match_tournament(uow, match_id)
    series = match.series if isinstance(match.series, dict) else None
    if series is None:
        if duel != 1:
            raise AllowlistError("Сейчас можно открыть только дуэль 1.", code="duel_order")
        match.door_duel = 1
    else:
        try:
            result = assign_duel(series, duel=duel, action_id=str(uuid4()))
        except SeriesError as exc:
            message = exc.reasons[0] if exc.reasons else "Этот номер сейчас нельзя открыть."
            raise AllowlistError(message, code=exc.code) from exc
        match.series = result.series
        match.door_duel = duel
    uow.matches.save(match)
    uow.commit()
    return get_match_join_list(uow, match_id=match_id)


def confirm_duel_pair(
    uow: UnitOfWork,
    *,
    match_id: str,
    player_a_id: str,
    player_b_id: str,
    transport: GameCommandTransport | None = None,
    correlation_id: str | None = None,
) -> dict[str, Any]:
    """Narrow the door to these two plus staff and outside guests. Does not start the duel."""
    match, _tournament = _load_match_tournament(uow, match_id)
    if match.door_duel not in {1, 2, 3}:
        raise AllowlistError("Сначала выберите номер дуэли.", code="duel_slot")
    series = match.series if isinstance(match.series, dict) else None
    if series is not None and series.get("phase") == "map":
        raise AllowlistError("Пока идёт карта, пару не меняем.", code="map_live")
    left = (player_a_id or "").strip()
    right = (player_b_id or "").strip()
    if not left or not right or left == right:
        raise AllowlistError("Нужен один игрок от каждой команды.", code="pair")
    rounds = series.get("rounds") if series is not None else []
    previous = _pair_ids(match)
    if isinstance(rounds, list) and rounds and previous != {left, right}:
        raise AllowlistError("Сначала перезапуск.", code="rounds")
    teams = chosen_team_ids(match) or _bracket_team_ids(uow, match)
    if len(teams) < 2:
        raise AllowlistError("Сначала выберите две команды.", code="teams")
    players = []
    for player_id in (left, right):
        player = uow.players.get(player_id)
        if player is None or player.team_id not in teams:
            raise AllowlistError("Игрок не из этих команд.", code="pair")
        if player.is_coach:
            raise AllowlistError("Тренер не играет дуэль.", code="coach")
        if steam_id64_or_none(player.steam_id) is None:
            raise AllowlistError("У игрока нет номера Steam.", code="steam_required")
        players.append(player)
    if players[0].team_id == players[1].team_id:
        raise AllowlistError("Нужен один игрок от каждой команды.", code="pair")
    match.door_pair = [left, right]
    uow.matches.save(match)
    uow.commit()
    fresh = uow.matches.get(match_id)
    steam_ids = collect_allowlist_steam_ids(uow, match_id=match_id)
    if fresh is not None and fresh.game_endpoint_url and steam_ids:
        sent = apply_match_allowlist(
            uow,
            match_id=match_id,
            transport=transport,
            correlation_id=correlation_id,
        )
        body = get_match_join_list(uow, match_id=match_id)
        body["ack_status"] = sent["ack_status"]
        body["error"] = sent["error"]
        return body
    return get_match_join_list(uow, match_id=match_id)


def open_team_door(
    uow: UnitOfWork,
    *,
    match_id: str,
    transport: GameCommandTransport | None = None,
    correlation_id: str | None = None,
) -> dict[str, Any]:
    """Widen the door. Only before the map, and only when this duel has no rounds."""
    match, _tournament = _load_match_tournament(uow, match_id)
    series = match.series if isinstance(match.series, dict) else None
    if series is not None and series.get("phase") == "map":
        raise AllowlistError("Пока идёт карта, дверь не открываем.", code="map_live")
    rounds = series.get("rounds") if series is not None else []
    if isinstance(rounds, list) and rounds:
        raise AllowlistError("Сначала перезапуск.", code="rounds")
    saved = list(match.door_pair) if match.door_pair else None
    if saved is None:
        return get_match_join_list(uow, match_id=match_id)
    match.door_pair = None
    uow.matches.save(match)
    uow.commit()
    fresh = uow.matches.get(match_id)
    steam_ids = collect_allowlist_steam_ids(uow, match_id=match_id)
    if fresh is None or not fresh.game_endpoint_url or not steam_ids:
        return get_match_join_list(uow, match_id=match_id)
    sent = apply_match_allowlist(
        uow,
        match_id=match_id,
        transport=transport,
        correlation_id=correlation_id,
    )
    if sent["ack_status"] != "confirmed":
        restored = uow.matches.get(match_id)
        if restored is not None:
            restored.door_pair = saved
            uow.matches.save(restored)
            uow.commit()
    body = get_match_join_list(uow, match_id=match_id)
    body["ack_status"] = sent["ack_status"]
    body["error"] = sent["error"]
    return body


def apply_match_allowlist(
    uow: UnitOfWork,
    *,
    match_id: str,
    transport: GameCommandTransport | None = None,
    correlation_id: str | None = None,
    commit: bool = True,
) -> dict[str, Any]:
    match = uow.matches.get(match_id)
    if match is None:
        raise KeyError(f"match not found: {match_id}")
    steam_ids = collect_allowlist_steam_ids(uow, match_id=match_id)
    if not steam_ids:
        raise AllowlistError("Некого пускать на сервер.", code="empty")
    if not match.game_endpoint_url:
        raise AllowlistError(
            "Нет адреса игрового сервера — сначала запусти матч на локальном сервере",
            code="no_endpoint",
        )
    client = transport or HttpGameCommandTransport()
    ack = client.send(
        endpoint_base=match.game_endpoint_url,
        command_id=str(uuid4()),
        command_type=TYPE_ALLOWLIST,
        match_id=match.id,
        server_id=match.game_server_id,
        payload={"steam_ids": steam_ids},
        correlation_id=correlation_id,
        command_secret=resolve_webhook_secret(match.webhook_secret),
    )
    record_allowlist_status(
        match,
        ack_status=ack.ack_status,
        error=ack.error,
        count=len(steam_ids),
    )
    uow.matches.save(match)
    if commit:
        uow.commit()
    return {
        "match_id": match.id,
        "steam_ids": steam_ids,
        "count": len(steam_ids),
        "ack_status": ack.ack_status,
        "error": ack.error,
        "server": server_status_public(match),
    }


def _kicked_ids(match: Any) -> list[str]:
    raw = getattr(match, "kicked_steam_ids", None) or []
    out: list[str] = []
    if not isinstance(raw, list):
        return out
    for item in raw:
        sid = steam_id64_or_none(str(item)) if item is not None else None
        if sid and sid not in out:
            out.append(sid)
    return out


def _live_humans(match: Any, kicked: set[str]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for raw in getattr(match, "live_players", None) or []:
        if not isinstance(raw, dict) or raw.get("side") not in {"team_a", "team_b"}:
            continue
        sid = steam_id64_or_none(str(raw.get("steam_id") or "") or None)
        if not sid or sid in seen:
            continue
        seen.add(sid)
        rows.append(
            {
                "name": str(raw.get("name") or sid),
                "steam_id": sid,
                "side": raw.get("side"),
                "kicked": sid in kicked,
            }
        )
    return rows


def _remember_kick(match: Any, steam_raw: str, *, present: bool) -> str:
    sid = steam_id64_or_none(steam_raw)
    if sid is None:
        raise AllowlistError("Убрать можно только человека с номером Steam.", code="steam")
    kicked = _kicked_ids(match)
    if present and sid not in kicked:
        kicked.append(sid)
    if not present:
        kicked = [item for item in kicked if item != sid]
    match.kicked_steam_ids = kicked
    return sid


def remove_from_server(
    uow: UnitOfWork,
    *,
    match_id: str,
    steam_raw: str,
    transport: GameCommandTransport | None = None,
    correlation_id: str | None = None,
) -> dict[str, Any]:
    """Cross a person off this match and resend the door. The team and staff lists stay."""
    match = uow.matches.get(match_id)
    if match is None:
        raise KeyError(f"match not found: {match_id}")
    _remember_kick(match, steam_raw, present=True)
    uow.matches.save(match)
    uow.commit()
    return _resend_door(uow, match_id=match_id, transport=transport, correlation_id=correlation_id)


def return_to_server(
    uow: UnitOfWork,
    *,
    match_id: str,
    steam_raw: str,
    transport: GameCommandTransport | None = None,
    correlation_id: str | None = None,
) -> dict[str, Any]:
    """Let a crossed-off person back on this match and resend the door."""
    match = uow.matches.get(match_id)
    if match is None:
        raise KeyError(f"match not found: {match_id}")
    _remember_kick(match, steam_raw, present=False)
    uow.matches.save(match)
    uow.commit()
    return _resend_door(uow, match_id=match_id, transport=transport, correlation_id=correlation_id)


def _resend_door(
    uow: UnitOfWork,
    *,
    match_id: str,
    transport: GameCommandTransport | None,
    correlation_id: str | None,
) -> dict[str, Any]:
    try:
        sent = apply_match_allowlist(
            uow,
            match_id=match_id,
            transport=transport,
            correlation_id=correlation_id,
        )
        ack = sent.get("ack_status")
        err = sent.get("error")
    except AllowlistError as exc:
        ack = exc.code
        err = exc.message
    body = get_match_join_list(uow, match_id=match_id)
    body["ack_status"] = ack
    body["error"] = err
    return body
