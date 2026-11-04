"""Organizer clicks on the duel card. The series column is the only write."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from typing import Any

from app.application.commands.get_match_join_list import (
    AllowlistError,
    apply_match_allowlist,
    collect_allowlist_steam_ids,
    named_pair_steams,
)
from app.application.commands.issue_match_command import issue_match_command
from app.application.commands.rebuild_overlay import rebuild_overlay_snapshot
from app.application.commands.write_audit import write_audit
from app.application.unit_of_work import UnitOfWork
from app.domain.audit.entities import ACTION_SERIES
from app.domain.match.entities import Match
from app.domain.match.game_command import TYPE_LOAD, TYPE_SPEC
from app.infrastructure.adapters.cs2.command_client import GameCommandTransport
from app.domain.match.series import (
    SeriesError,
    add_round,
    arm_duel,
    ban_maps,
    begin_deathmatch,
    begin_duel,
    declare_rounds,
    dismiss_pending,
    spectator_targets,
    duel_score,
    finish_map,
    map_load_target,
    open_series,
    ready_to_start_map,
    reset_duel,
    set_ot,
    set_players,
    set_side,
    start_map,
    void_last_round,
)


class SeriesConflict(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def apply_series_action(
    uow: UnitOfWork,
    *,
    match_id: str,
    action: str,
    action_id: str,
    expected_version: int | None,
    actor_type: str,
    actor_id: str | None = None,
    correlation_id: str | None = None,
    maps: list[str] | None = None,
    winner: str | None = None,
    by: str | None = None,
    side: str | None = None,
    mark: str | None = None,
    player_a_name: str | None = None,
    player_a_id: str | None = None,
    player_a_steam: str | None = None,
    player_b_name: str | None = None,
    player_b_id: str | None = None,
    player_b_steam: str | None = None,
    marks: list[str] | None = None,
    transport: GameCommandTransport | None = None,
) -> dict[str, Any]:
    match = uow.matches.get(match_id)
    if match is None:
        raise KeyError(f"match not found: {match_id}")

    seen = []
    if isinstance(match.series, dict):
        seen = match.series.get("seen") or []
    if action_id in seen:
        return {"match": match.to_public_dict(), "duplicate": True}

    if match.series is None:
        if action != "open":
            raise SeriesError("series")
    elif expected_version is None or int(match.series.get("version") or 0) != expected_version:
        raise SeriesConflict("series_version")

    if action == "show_map":
        return _show_series_map(
            uow,
            match,
            maps=list(maps or []),
            action_id=action_id,
            actor_type=actor_type,
            actor_id=actor_id,
            correlation_id=correlation_id,
            transport=transport,
        )

    if action == "bench":
        if not isinstance(match.series, dict):
            raise SeriesError("series")
        steam_ids = spectator_targets(match.series, list(match.live_players or []))
        sent = issue_match_command(
            uow,
            match_id=match.id,
            command_type=TYPE_SPEC,
            payload={"steam_ids": steam_ids},
            command_id=action_id,
            correlation_id=correlation_id,
            transport=transport,
            commit=False,
        )
        if not sent.get("confirmed"):
            raise SeriesError("spec", ["Не вышло перевести в наблюдатели."])
        return {"match": match.to_public_dict(), "duplicate": False}

    if action == "start":
        if not isinstance(match.series, dict):
            raise SeriesError("series")
        ready_to_start_map(match.series)
        saved_pair = list(match.door_pair) if match.door_pair else None
        match.door_pair = None
        try:
            sent = apply_match_allowlist(
                uow,
                match_id=match.id,
                transport=transport,
                correlation_id=correlation_id,
                commit=False,
            )
        except AllowlistError as exc:
            match.door_pair = saved_pair
            raise SeriesError("door", [exc.message]) from exc
        if sent.get("ack_status") != "confirmed":
            match.door_pair = saved_pair
            raise SeriesError(
                "door",
                ["Сервер не подтвердил список команд. Карта не загружена."],
            )
    if action == "arm":
        named = named_pair_steams(uow, match)
        if named is None:
            raise SeriesError(
                "start_refused",
                ["Сначала назовите двух игроков. Дверь ещё на обе команды."],
            )
        if len(named) != 2:
            raise SeriesError("start_refused", ["У названной пары нет номера Steam."])
        server_id = match.game_server_id
        server = uow.game_servers.get(server_id) if server_id else None
        result = arm_duel(
            match.series if isinstance(match.series, dict) else {},
            allowlist=set(collect_allowlist_steam_ids(uow, match_id=match.id)),
            players=list(match.live_players or []),
            seen_at=server.last_heartbeat if server is not None else None,
            now=datetime.now(UTC),
            action_id=action_id,
            named_steams=named,
        )
    else:
        result = _dispatch(
            match,
            action=action,
            action_id=action_id,
            maps=maps,
            winner=winner,
            by=by,
            side=side,
            mark=mark,
            player_a_name=player_a_name,
            player_a_id=player_a_id,
            player_a_steam=player_a_steam,
            player_b_name=player_b_name,
            player_b_id=player_b_id,
            player_b_steam=player_b_steam,
            marks=marks,
        )
    if result.duplicate:
        return {"match": match.to_public_dict(), "duplicate": True}

    series = result.series
    match.series = series
    load: dict[str, Any] | None = None
    if result.zero_map_score:
        chosen_row = next(
            (row for row in series["maps"] if isinstance(row, dict) and row.get("state") == "chosen"),
            None,
        )
        chosen = chosen_row.get("name") if isinstance(chosen_row, dict) else None
        workshop = chosen_row.get("workshop_id") if isinstance(chosen_row, dict) else None
        match.score_team_a = 0
        match.score_team_b = 0
        match.round_number = 0
        if isinstance(chosen, str):
            match.map_name = chosen
        match.version += 1
        load = _queue_map_change(
            uow,
            match,
            chosen if isinstance(chosen, str) else None,
            correlation_id,
            transport,
            workshop if isinstance(workshop, str) and workshop else None,
            command_id=_load_command_id(action_id),
        )
    if action == "finish":
        match.door_duel = None
        match.door_pair = None
        if match.game_endpoint_url:
            try:
                apply_match_allowlist(
                    uow,
                    match_id=match.id,
                    transport=transport,
                    correlation_id=correlation_id,
                    commit=False,
                )
            except AllowlistError:
                pass

    score_a, score_b = duel_score(series)
    write_audit(
        uow,
        match_id=match.id,
        tournament_id=match.tournament_id,
        action=ACTION_SERIES,
        actor_type=actor_type,
        actor_id=actor_id,
        correlation_id=correlation_id,
        payload={
            "kind": action,
            "duel": series.get("duel"),
            "phase": series.get("phase"),
            "score_a": score_a,
            "score_b": score_b,
        },
    )
    uow.matches.save(match)
    rebuild_overlay_snapshot(uow, match, correlation_id=correlation_id, notify=True)
    body: dict[str, Any] = {"match": match.to_public_dict(), "duplicate": False}
    if load is not None:
        body["load"] = load
    return body


def _dispatch(
    match: Match,
    *,
    action: str,
    action_id: str,
    maps: list[str] | None,
    winner: str | None,
    by: str | None,
    side: str | None,
    mark: str | None,
    player_a_name: str | None,
    player_a_id: str | None,
    player_a_steam: str | None,
    player_b_name: str | None,
    player_b_id: str | None,
    player_b_steam: str | None,
    marks: list[str] | None,
):
    series = match.series
    if action == "open":
        return open_series(series if isinstance(series, dict) else None, list(maps or []), action_id=action_id)
    if not isinstance(series, dict):
        raise SeriesError("series")
    if action == "deathmatch":
        return begin_deathmatch(series, action_id=action_id)
    if action == "duel":
        return begin_duel(series, action_id=action_id)
    if action == "players":
        return set_players(
            series,
            a={
                "name": player_a_name or "",
                "player_id": player_a_id,
                "steam_id": player_a_steam,
            },
            b={
                "name": player_b_name or "",
                "player_id": player_b_id,
                "steam_id": player_b_steam,
            },
            action_id=action_id,
        )
    if action == "round":
        return add_round(series, winner=winner or "", action_id=action_id)
    if action == "history":
        return declare_rounds(
            series,
            marks=list(marks or []),
            action_id=action_id,
            seen_seq=match.last_sequence,
        )
    if action == "skip":
        return dismiss_pending(series, action_id=action_id)
    if action == "ban":
        return ban_maps(series, by=by or "", maps=list(maps or []), action_id=action_id)
    if action == "void":
        return void_last_round(series, action_id=action_id)
    if action == "reset":
        return reset_duel(series, action_id=action_id)
    if action == "side":
        return set_side(series, side=side or "", action_id=action_id)
    if action == "start":
        return start_map(series, action_id=action_id)
    if action == "finish":
        return finish_map(series, action_id=action_id)
    if action == "ot":
        return set_ot(series, mark=mark or "", action_id=action_id)
    raise SeriesError("action")


def _show_series_map(
    uow: UnitOfWork,
    match: Match,
    *,
    maps: list[str],
    action_id: str,
    actor_type: str,
    actor_id: str | None,
    correlation_id: str | None,
    transport: GameCommandTransport | None,
) -> dict[str, Any]:
    """Load one series map on the server. Score, bans, phase and the door stay."""
    series = match.series if isinstance(match.series, dict) else None
    if series is None:
        raise SeriesError("series")
    if len(maps) != 1:
        raise SeriesError("map_name")
    name, workshop = map_load_target(series, maps[0])
    phase = series.get("phase")
    load = _queue_map_change(
        uow,
        match,
        name,
        correlation_id,
        transport,
        workshop,
        command_id=_load_command_id(action_id),
    )
    fresh = uow.matches.get(match.id) or match
    write_audit(
        uow,
        match_id=match.id,
        tournament_id=match.tournament_id,
        action=ACTION_SERIES,
        actor_type=actor_type,
        actor_id=actor_id,
        correlation_id=correlation_id,
        payload={"kind": "show_map", "map": name, "phase": phase},
    )
    return {"match": fresh.to_public_dict(), "duplicate": False, "load": load}


def _load_command_id(action_id: str) -> str:
    """Same press keeps the same load id, so a retry does not change the map twice."""
    if 1 <= len(action_id) <= 36:
        return action_id
    return "ld" + hashlib.sha256(action_id.encode()).hexdigest()[:30]


def _queue_map_change(
    uow: UnitOfWork,
    match: Match,
    map_name: str | None,
    correlation_id: str | None,
    transport: GameCommandTransport | None = None,
    workshop_id: str | None = None,
    command_id: str | None = None,
) -> dict[str, Any]:
    """Ask the game server to change map and hold it paused once the map is up."""
    if not map_name or not match.game_endpoint_url:
        return {"queued": False, "reason": "no_server"}
    payload: dict[str, Any] = {"map": map_name, "hold": True}
    if isinstance(workshop_id, str) and workshop_id:
        payload["workshop_id"] = workshop_id
    try:
        ack = issue_match_command(
            uow,
            match_id=match.id,
            command_type=TYPE_LOAD,
            payload=payload,
            command_id=command_id,
            correlation_id=correlation_id,
            transport=transport,
            commit=False,
        )
    except (OSError, ValueError):
        return {"queued": False, "reason": "load_failed"}
    if ack.get("confirmed"):
        match.desired_paused = True
        uow.matches.save(match)
    return {
        "queued": bool(ack.get("confirmed")),
        "ack_status": ack.get("ack_status"),
    }
