"""Pause the game server, and optionally ask the broadcast to follow."""

from __future__ import annotations

import hashlib
import logging
from typing import Any

from app.application.commands.issue_match_command import issue_match_command
from app.application.commands.update_production import patch_production
from app.application.commands.write_audit import write_audit
from app.application.unit_of_work import UnitOfWork
from app.domain.audit.entities import ACTION_MATCH_CANCELLED
from app.domain.match.entities import MATCH_CANCELLED
from app.domain.match.game_command import CMD_CONFIRMED, TYPE_PAUSE, TYPE_RESUME, TYPE_SPEC
from app.domain.production.entities import AGENT_CONNECTED, SCENE_BREAK, SCENE_INGAME, SCENE_WINNER
from app.domain.tournament.steam_id import steam_id64_or_none
from app.infrastructure.adapters.cs2.command_client import GameCommandTransport

log = logging.getLogger(__name__)


def hold_command_id(kind: str, match_id: str, generation: int) -> str:
    """Stable id for the current pause or the resume that ends it. Fits 36 characters."""
    if kind not in {"pause", "resume"}:
        raise ValueError(kind)
    digest = hashlib.sha256(f"{kind}|{match_id}|{generation}".encode()).hexdigest()
    prefix = "sp" if kind == "pause" else "sr"
    return prefix + digest[:30]


def pause_server(
    uow: UnitOfWork,
    *,
    match_id: str,
    correlation_id: str | None = None,
    transport: GameCommandTransport | None = None,
    commit: bool = True,
) -> dict[str, Any]:
    """Pause once. A repeat while this pause still stands does not send again."""
    return _hold(
        uow,
        match_id=match_id,
        kind="pause",
        correlation_id=correlation_id,
        transport=transport,
        commit=commit,
    )


def resume_server(
    uow: UnitOfWork,
    *,
    match_id: str,
    correlation_id: str | None = None,
    transport: GameCommandTransport | None = None,
    commit: bool = True,
) -> dict[str, Any]:
    """Lift the current pause. The next pause gets a new command id."""
    return _hold(
        uow,
        match_id=match_id,
        kind="resume",
        correlation_id=correlation_id,
        transport=transport,
        commit=commit,
    )


def break_broadcast(
    uow: UnitOfWork,
    *,
    match_id: str,
    correlation_id: str | None = None,
    transport: GameCommandTransport | None = None,
) -> dict[str, Any]:
    """Pause, then ask for the break picture. A missed picture does not undo the pause."""
    return _with_scene(
        uow,
        match_id=match_id,
        kind="pause",
        scene=SCENE_BREAK,
        correlation_id=correlation_id,
        transport=transport,
    )


def return_broadcast(
    uow: UnitOfWork,
    *,
    match_id: str,
    correlation_id: str | None = None,
    transport: GameCommandTransport | None = None,
) -> dict[str, Any]:
    """Lift the pause, then ask for the game picture."""
    return _with_scene(
        uow,
        match_id=match_id,
        kind="resume",
        scene=SCENE_INGAME,
        correlation_id=correlation_id,
        transport=transport,
    )


def _hold(
    uow: UnitOfWork,
    *,
    match_id: str,
    kind: str,
    correlation_id: str | None,
    transport: GameCommandTransport | None,
    commit: bool,
) -> dict[str, Any]:
    match = uow.matches.get(match_id)
    if match is None:
        raise KeyError("match not found")
    if match.status == MATCH_CANCELLED:
        raise ValueError("матч отменён, паузу снять нельзя")
    generation = _confirmed_resumes(uow, match_id)
    sent = issue_match_command(
        uow,
        match_id=match_id,
        command_type=TYPE_PAUSE if kind == "pause" else TYPE_RESUME,
        command_id=hold_command_id(kind, match_id, generation),
        correlation_id=correlation_id,
        transport=transport,
        commit=commit,
        retry_failed=True,
    )
    match = sent.get("match") if isinstance(sent.get("match"), dict) else {}
    return {
        "confirmed": bool(sent.get("confirmed")),
        "command_id": sent.get("command_id"),
        "paused": bool(match.get("actual_paused")),
        "scene": None,
        "scene_live": False,
        "match": sent.get("match"),
    }


def _with_scene(
    uow: UnitOfWork,
    *,
    match_id: str,
    kind: str,
    scene: str,
    correlation_id: str | None,
    transport: GameCommandTransport | None,
) -> dict[str, Any]:
    body = _hold(
        uow,
        match_id=match_id,
        kind=kind,
        correlation_id=correlation_id,
        transport=transport,
        commit=True,
    )
    if not body["confirmed"]:
        return body
    live = _agent_live(uow, match_id)
    try:
        patch_production(
            uow,
            match_id=match_id,
            desired_scene=scene,
            correlation_id=correlation_id,
        )
        uow.commit()
    except Exception:
        log.warning("broadcast picture did not change after the server hold", exc_info=True)
        uow.rollback()
        live = False
        scene = ""
    body["scene"] = scene or None
    body["scene_live"] = bool(scene) and live
    return body


def _agent_live(uow: UnitOfWork, match_id: str) -> bool:
    session = uow.production.get(match_id)
    return session is not None and session.agent_status == AGENT_CONNECTED


def side_steam_ids(match: Any, *, side: str | None = None) -> list[str]:
    """Humans sitting on a side. Bots, GOTV and people without a Steam number are left out."""
    found: list[str] = []
    seen: set[str] = set()
    for raw in getattr(match, "live_players", None) or []:
        if not isinstance(raw, dict):
            continue
        sitting = raw.get("side")
        if sitting not in {"team_a", "team_b"}:
            continue
        if side is not None and sitting != side:
            continue
        sid = steam_id64_or_none(str(raw.get("steam_id") or "") or None)
        if sid and sid not in seen:
            seen.add(sid)
            found.append(sid)
    return found


def hold_losing_side(
    uow: UnitOfWork,
    *,
    match_id: str,
    side: str,
    correlation_id: str | None = None,
    transport: GameCommandTransport | None = None,
    commit: bool = False,
) -> dict[str, Any]:
    """Pause if the server is not already held, then move the losing side to spectator."""
    match = uow.matches.get(match_id)
    if match is None:
        raise KeyError("match not found")
    paused = None
    if not match.actual_paused:
        paused = pause_server(
            uow,
            match_id=match_id,
            correlation_id=correlation_id,
            transport=transport,
            commit=False,
        )
    match = uow.matches.get(match_id) or match
    steams = side_steam_ids(match, side=side)
    spec = None
    if steams:
        spec = issue_match_command(
            uow,
            match_id=match_id,
            command_type=TYPE_SPEC,
            payload={"steam_ids": steams},
            command_id=_spec_command_id("forfeit", match_id, side),
            correlation_id=correlation_id,
            transport=transport,
            commit=False,
        )
    if commit:
        uow.commit()
    return {"paused": paused, "spec": spec, "steam_ids": steams}


def cancel_match(
    uow: UnitOfWork,
    *,
    match_id: str,
    actor_type: str,
    actor_id: str | None = None,
    correlation_id: str | None = None,
    transport: GameCommandTransport | None = None,
) -> dict[str, Any]:
    """Close the match with no winner. A second press does not move people again."""
    match = uow.matches.get(match_id)
    if match is None:
        raise KeyError("match not found")
    if match.status == MATCH_CANCELLED:
        scene, scene_live = _cancelled_picture(
            uow, match_id=match_id, correlation_id=correlation_id
        )
        fresh = uow.matches.get(match_id) or match
        return {
            "confirmed": True,
            "duplicate": True,
            "winner": None,
            "paused": fresh.actual_paused,
            "scene": scene,
            "scene_live": scene_live,
            "match": fresh.to_public_dict(),
        }
    score_a, score_b = match.score_team_a, match.score_team_b
    steams = side_steam_ids(match)
    paused = pause_server(
        uow,
        match_id=match_id,
        correlation_id=correlation_id,
        transport=transport,
        commit=False,
    )
    spec_ok = True
    if steams:
        spec = issue_match_command(
            uow,
            match_id=match_id,
            command_type=TYPE_SPEC,
            payload={"steam_ids": steams},
            command_id=_spec_command_id("cancel", match_id, "both"),
            correlation_id=correlation_id,
            transport=transport,
            commit=False,
        )
        spec_ok = bool(spec.get("confirmed"))
    match = uow.matches.get(match_id) or match
    match.status = MATCH_CANCELLED
    match.score_team_a = score_a
    match.score_team_b = score_b
    match.version += 1
    uow.matches.save(match)
    write_audit(
        uow,
        match_id=match.id,
        tournament_id=match.tournament_id,
        action=ACTION_MATCH_CANCELLED,
        actor_type=actor_type,
        actor_id=actor_id,
        correlation_id=correlation_id,
        payload={"winner": None, "score_a": score_a, "score_b": score_b},
    )
    uow.commit()
    scene, scene_live = _cancelled_picture(
        uow, match_id=match_id, correlation_id=correlation_id
    )
    fresh = uow.matches.get(match_id) or match
    return {
        "confirmed": bool(paused.get("confirmed")) and spec_ok,
        "duplicate": False,
        "winner": None,
        "paused": fresh.actual_paused,
        "scene": scene,
        "scene_live": scene_live,
        "match": fresh.to_public_dict(),
    }


def _cancelled_picture(
    uow: UnitOfWork,
    *,
    match_id: str,
    correlation_id: str | None,
) -> tuple[str | None, bool]:
    """Ask the broadcast for the end card. A missed picture does not undo the cancel."""
    live = _agent_live(uow, match_id)
    session = uow.production.get(match_id)
    if session is not None and session.desired_scene == SCENE_WINNER:
        return SCENE_WINNER, live
    try:
        patch_production(
            uow,
            match_id=match_id,
            desired_scene=SCENE_WINNER,
            correlation_id=correlation_id,
        )
        uow.commit()
    except Exception:
        log.warning("cancelled match did not reach the end card", exc_info=True)
        uow.rollback()
        return None, False
    return SCENE_WINNER, live


def _spec_command_id(kind: str, match_id: str, side: str) -> str:
    digest = hashlib.sha256(f"{kind}|{match_id}|{side}".encode()).hexdigest()
    return "cs" + digest[:30]


def _confirmed_resumes(uow: UnitOfWork, match_id: str) -> int:
    rows = uow.game_commands.list_for_match(match_id)
    return sum(
        1
        for row in rows
        if row.command_type == TYPE_RESUME and row.status == CMD_CONFIRMED
    )
