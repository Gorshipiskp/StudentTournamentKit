"""Ingest normalized CS2 event → Match + event_id dedup + outbox."""

from __future__ import annotations

import hashlib
import logging
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from app.application.commands.finalize_demo import finalize_match_demo
from app.application.commands.issue_match_command import issue_match_command
from app.application.commands.judge_review import (
    mark_review_paused_if_pending,
    maybe_arm_pause_on_round_start,
    notify_review_status,
)
from app.application.commands.rebuild_overlay import rebuild_overlay_snapshot
from app.application.commands.write_audit import write_audit
from app.application.unit_of_work import UnitOfWork
from app.domain.audit.entities import ACTION_SYSTEM_ROUND_END, ACTOR_SYSTEM
from app.domain.match.apply import apply_game_event
from app.domain.match.series import duel_controls_due
from app.domain.match.game_command import TYPE_PAUSE, TYPE_SPEC
from app.domain.match.live_players import apply_live_players
from app.domain.match.events import (
    MATCH_RECONCILE_NEEDED,
    MATCH_SCORE_UPDATED,
    MATCH_STATUS_CHANGED,
)
from app.domain.match.messages import JUDGE_REVIEW_TECH_PAUSE
from app.domain.overlay.live_fx import (
    ACTION_EVENT_TYPES,
    FX_EVENT_TYPES,
    auto_mvp_enabled,
    build_live_action,
    build_live_fx,
    prepare_round_win_mvp,
)
from app.domain.overlay.player_cards import platform_players_by_steam
from app.domain.shared.outbox import OutboxMessage
from app.infrastructure.adapters.cs2.command_client import GameCommandTransport


def ingest_cs2_event(
    uow: UnitOfWork,
    *,
    event_id: str,
    sequence: int,
    server_id: str,
    match_id: str,
    event_type: str,
    payload: dict[str, Any],
    correlation_id: str | None = None,
    transport: GameCommandTransport | None = None,
) -> dict[str, Any]:
    """Apply one game event inside caller's UoW transaction (caller commits)."""
    if uow.game_events.exists(event_id):
        match = uow.matches.get(match_id)
        if match is not None and event_type == "round_end":
            # The round is already stored. A dropped pause or spectator move can
            # still be finished: the same command id does not run twice once it worked.
            _finish_duel_controls(
                uow,
                match,
                correlation_id=correlation_id,
                transport=transport,
            )
        return {
            "status": "duplicate",
            "event_id": event_id,
            "match_id": match_id,
            "applied": False,
            "match": match.to_public_dict() if match else None,
        }

    match = uow.matches.get(match_id)
    if match is None:
        return {
            "status": "not_found",
            "event_id": event_id,
            "match_id": match_id,
            "applied": False,
            "match": None,
        }

    uow.game_events.add(
        event_id=event_id,
        match_id=match_id,
        sequence=sequence,
        event_type=event_type,
        server_id=server_id,
        payload=payload,
    )

    result = apply_game_event(
        match,
        event_type=event_type,
        sequence=sequence,
        payload=payload,
        server_id=server_id,
    )

    armed_pause: dict[str, Any] | None = None
    out_demo: dict[str, Any] | None = None
    review_pause_synced = False
    players_changed = False
    if result.applied:
        if event_type == "tech_pause_started":
            review_pause_synced = mark_review_paused_if_pending(match)
        if event_type == "round_start":
            phase = payload.get("phase") if isinstance(payload.get("phase"), str) else None
            armed_pause = maybe_arm_pause_on_round_start(
                uow,
                match,
                phase=phase,
                correlation_id=correlation_id,
                transport=transport,
            )
            match = uow.matches.get(match_id) or match
        if event_type == "heartbeat" and _touch_server_heartbeat(uow, match, payload):
            _reapply_allowlist_after_bridge_update(
                uow,
                match,
                payload,
                transport=transport,
                correlation_id=correlation_id,
            )
        players_changed = apply_live_players(
            match,
            payload.get("players") if isinstance(payload, dict) else None,
        )
        if event_type == "match_completed" and not uow.demos.list_for_match(match.id):
            source = payload.get("demo_path") or payload.get("source_demo_path")
            if not isinstance(source, str):
                source = None
            demo = finalize_match_demo(
                uow,
                match_id=match.id,
                source_path=source,
                map_name=match.map_name,
            )
            out_demo = demo.to_public_dict()

    if result.applied or result.reason in {"out_of_order", "server_mismatch"}:
        uow.matches.save(match)
    if result.applied and result.duel_wrote:
        # The row is in the database before a pause or a spectator move can fail.
        uow.commit()
    if result.applied and event_type == "round_end":
        _finish_duel_controls(
            uow,
            match,
            correlation_id=correlation_id,
            transport=transport,
        )
    if result.applied:
        if event_type == "round_end":
            write_audit(
                uow,
                match_id=match.id,
                action=ACTION_SYSTEM_ROUND_END,
                actor_type=ACTOR_SYSTEM,
                tournament_id=match.tournament_id,
                payload={
                    "round": match.round_number,
                    "score": {
                        "team_a": match.score_team_a,
                        "team_b": match.score_team_b,
                    },
                },
                correlation_id=correlation_id,
            )
        _enqueue_outbox(uow, match, result, correlation_id=correlation_id)
        # armed_pause already notified via maybe_arm_pause_on_round_start
        if review_pause_synced:
            notify_review_status(uow, match, JUDGE_REVIEW_TECH_PAUSE)
        elif armed_pause is None and event_type in FX_EVENT_TYPES:
            fx = build_live_fx(event_type, payload, sequence=sequence)
            if event_type == "round_end" and fx is not None:
                overlay = uow.overlays.get(match.id)
                by_steam = platform_players_by_steam(
                    [
                        player
                        for team in uow.teams.list_for_tournament(match.tournament_id)
                        for player in uow.players.list_for_team(team.id)
                    ]
                )
                fx = prepare_round_win_mvp(
                    fx,
                    payload if isinstance(payload, dict) else None,
                    auto_mvp=auto_mvp_enabled(
                        overlay.manual_overrides if overlay else None
                    ),
                    by_steam=by_steam,
                )
            rebuild_overlay_snapshot(
                uow,
                match,
                correlation_id=correlation_id,
                notify=True,
                live_fx=fx,
            )
        elif armed_pause is None and event_type in ACTION_EVENT_TYPES:
            action = build_live_action(event_type, payload, sequence=sequence)
            rebuild_overlay_snapshot(
                uow,
                match,
                correlation_id=correlation_id,
                notify=True,
                live_action=action,
            )
        elif armed_pause is None and event_type == "round_start":
            # Update round on scoreboard; keep any active round_win FX; drop kill chip.
            rebuild_overlay_snapshot(
                uow,
                match,
                correlation_id=correlation_id,
                notify=True,
                clear_action=True,
            )
        elif armed_pause is None and _should_rebuild_overlay(result):
            rebuild_overlay_snapshot(
                uow,
                match,
                correlation_id=correlation_id,
                notify=True,
            )
        elif armed_pause is None and event_type == "heartbeat" and players_changed:
            rebuild_overlay_snapshot(
                uow,
                match,
                correlation_id=correlation_id,
                notify=True,
            )
        elif armed_pause is None and (
            event_type in {"tech_pause_started", "tech_pause_ended"}
        ):
            # Pause flag changed without match status transition — still refresh banner
            rebuild_overlay_snapshot(
                uow,
                match,
                correlation_id=correlation_id,
                notify=True,
            )

    out: dict[str, Any] = {
        "status": "ok" if result.applied else "rejected",
        "event_id": event_id,
        "match_id": match_id,
        "applied": result.applied,
        "reason": result.reason,
        "reconcile_needed": match.reconcile_needed,
        "transitions": list(result.transitions),
        "match": match.to_public_dict(),
    }
    if armed_pause is not None:
        out["armed_pause"] = {
            "confirmed": armed_pause.get("confirmed"),
            "command_id": armed_pause.get("command_id"),
            "status": armed_pause.get("status"),
        }
    if out_demo is not None:
        out["demo"] = out_demo
    return out


def _touch_server_heartbeat(
    uow: UnitOfWork,
    match,
    payload: dict[str, Any],
) -> bool:
    sid = match.game_server_id
    if not sid:
        return False
    server = uow.game_servers.get(sid)
    if server is None:
        return False
    server.last_heartbeat = datetime.now(UTC)
    previous = server.bridge_version
    bv = payload.get("bridge_version")
    pv = payload.get("protocol_version")
    changed = isinstance(bv, str) and bool(bv) and isinstance(previous, str) and bool(previous) and bv != previous
    if isinstance(bv, str) and not changed:
        server.bridge_version = bv
    if isinstance(pv, str):
        server.protocol_version = pv
    uow.game_servers.save(server)
    return changed


def _reapply_allowlist_after_bridge_update(
    uow: UnitOfWork,
    match,
    payload: dict[str, Any],
    *,
    transport: GameCommandTransport | None,
    correlation_id: str | None,
) -> None:
    """Состав уходит до записи новой версии. Иначе неудача больше не повторится."""
    import logging

    bv = payload.get("bridge_version")
    if not isinstance(bv, str) or not bv:
        return
    try:
        from app.application.commands.get_match_join_list import (
            AllowlistError,
            apply_match_allowlist,
        )

        result = apply_match_allowlist(
            uow,
            match_id=match.id,
            transport=transport,
            correlation_id=correlation_id,
            commit=False,
        )
    except AllowlistError as exc:
        if exc.code != "empty":
            logging.getLogger("stk.bridge").warning(
                "allowlist resend after bridge version change failed",
                exc_info=True,
            )
            return
        result = None
    except Exception:
        logging.getLogger("stk.bridge").warning(
            "allowlist resend after bridge version change failed",
            exc_info=True,
        )
        return
    if result is not None and result.get("ack_status") not in {"confirmed", "duplicate"}:
        logging.getLogger("stk.bridge").warning(
            "allowlist resend after bridge version change was not confirmed"
        )
        return
    sid = match.game_server_id
    server = uow.game_servers.get(sid) if sid else None
    if server is None:
        return
    server.bridge_version = bv
    uow.game_servers.save(server)


def _should_rebuild_overlay(result) -> bool:
    """Bump overlay when score/status (or pause) visible on broadcast changes."""
    interesting = {"score_updated", "status_changed"}
    return bool(interesting.intersection(result.transitions))


def _enqueue_outbox(uow: UnitOfWork, match, result, *, correlation_id: str | None) -> None:
    if "status_changed" in result.transitions:
        uow.outbox.add(
            OutboxMessage(
                id=str(uuid4()),
                event_type=MATCH_STATUS_CHANGED,
                aggregate_type="match",
                aggregate_id=match.id,
                payload={
                    "match_id": match.id,
                    "from_status": result.previous_status,
                    "to_status": match.status,
                    "score": {
                        "team_a": match.score_team_a,
                        "team_b": match.score_team_b,
                    },
                },
                correlation_id=correlation_id,
            )
        )
    if "score_updated" in result.transitions:
        uow.outbox.add(
            OutboxMessage(
                id=str(uuid4()),
                event_type=MATCH_SCORE_UPDATED,
                aggregate_type="match",
                aggregate_id=match.id,
                payload={
                    "match_id": match.id,
                    "score": {
                        "team_a": match.score_team_a,
                        "team_b": match.score_team_b,
                    },
                    "round": match.round_number,
                },
                correlation_id=correlation_id,
            )
        )
    if "reconcile_needed" in result.transitions:
        uow.outbox.add(
            OutboxMessage(
                id=str(uuid4()),
                event_type=MATCH_RECONCILE_NEEDED,
                aggregate_type="match",
                aggregate_id=match.id,
                payload={
                    "match_id": match.id,
                    "last_sequence": match.last_sequence,
                },
                correlation_id=correlation_id,
            )
        )


def _finish_duel_controls(
    uow: UnitOfWork,
    match,
    *,
    correlation_id: str | None,
    transport: GameCommandTransport | None,
) -> None:
    series = match.series if isinstance(getattr(match, "series", None), dict) else None
    pause, spec_pair = duel_controls_due(series)
    if not pause and not spec_pair:
        return
    try:
        _follow_armed_round(
            uow,
            match,
            pause=pause,
            spec_pair=spec_pair,
            correlation_id=correlation_id,
            transport=transport,
        )
    except Exception:
        logging.getLogger("stk.bridge").warning(
            "duel pause or spectator move failed match_id=%s",
            getattr(match, "id", None),
            exc_info=True,
        )
        return
    fresh = uow.matches.get(match.id)
    if fresh is None:
        return
    match.actual_paused = fresh.actual_paused
    match.desired_paused = fresh.desired_paused


def control_command_id(kind: str, match_id: str, duel: object, rounds: list[Any]) -> str:
    """Stable id that fits the command column (36) and changes when the round is rewritten.

    A confirmed pause must not block the same window after that round is voided and
    played again. A retry of the same server round keeps the id, so a failed send
    is repeated instead of forgotten. The match id is a full uuid, so the readable
    form does not fit the column and would be dropped.
    """
    last = rounds[-1] if rounds else None
    seq = last.get("seq") if isinstance(last, dict) else None
    stamp = str(seq) if isinstance(seq, int) else "-"
    raw = f"{kind}|{match_id}|{duel}|{len(rounds)}|{stamp}"
    digest = hashlib.sha256(raw.encode()).hexdigest()[:30]
    return ("dp" if kind == "pause" else "ds") + digest


def _follow_armed_round(
    uow: UnitOfWork,
    match,
    *,
    pause: bool,
    spec_pair: bool,
    correlation_id: str | None,
    transport: GameCommandTransport | None,
) -> None:
    """Pause a closed window, then move the pair. A miss does not undo the score."""
    series = match.series if isinstance(match.series, dict) else {}
    rounds = series.get("rounds") if isinstance(series.get("rounds"), list) else []
    duel = series.get("duel") or 1
    if pause and not match.actual_paused:
        _issue_stable(
            uow,
            match,
            command_type=TYPE_PAUSE,
            payload={},
            base_id=control_command_id("pause", match.id, duel, rounds),
            correlation_id=correlation_id,
            transport=transport,
        )
    if not spec_pair:
        return
    players = series.get("players") if isinstance(series.get("players"), dict) else {}
    steam_ids: list[str] = []
    for key in ("a", "b"):
        person = players.get(key)
        steam = person.get("steam_id") if isinstance(person, dict) else None
        if isinstance(steam, str) and steam:
            steam_ids.append(steam)
    if len(steam_ids) != 2:
        return
    _issue_stable(
        uow,
        match,
        command_type=TYPE_SPEC,
        payload={"steam_ids": steam_ids},
        base_id=control_command_id("spec", match.id, duel, rounds),
        correlation_id=correlation_id,
        transport=transport,
    )


def _issue_stable(
    uow: UnitOfWork,
    match,
    *,
    command_type: str,
    payload: dict[str, Any],
    base_id: str,
    correlation_id: str | None,
    transport: GameCommandTransport | None,
) -> None:
    """Same id until the bridge confirms it. A failed try is sent again, not forgotten."""
    issue_match_command(
        uow,
        match_id=match.id,
        command_type=command_type,
        payload=payload,
        command_id=base_id,
        correlation_id=correlation_id,
        transport=transport,
        commit=False,
        retry_failed=True,
    )
