"""Match HTTP API — create, get, game commands (Game Slice)."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field

from app.application.commands.apply_series import SeriesConflict, apply_series_action
from app.application.commands.create_match import create_match
from app.application.commands.game_server_registry import (
    RegistryConflict,
    assign_server_to_match,
)
from app.application.commands.issue_match_command import issue_match_command
from app.application.commands.judge_review import (
    JudgeConflict,
    cancel_review,
    request_review,
    resolve_review,
)
from app.application.commands.rebuild_overlay import apply_overlay_override, get_overlay_message
from app.application.commands.apply_overlay_fx import apply_overlay_fx
from app.application.commands.staff_links import create_match_staff_links
from app.application.commands.start_match import (
    MatchStartError,
    reopen_match,
    start_match_fake,
    start_match_live,
)
from app.application.commands.sync_match_scoreboard import sync_match_scoreboard
from app.application.commands.get_match_health import get_match_health
from app.application.commands.get_match_join_list import (
    AllowlistError,
    add_allowlist_extra,
    add_tournament_staff,
    apply_match_allowlist,
    choose_door_teams,
    confirm_duel_pair,
    get_match_join_list,
    open_team_door,
    remove_from_server,
    remove_tournament_staff,
    return_to_server,
    select_duel_number,
)
from app.application.commands.update_production import (
    ProductionConflict,
    get_production,
    patch_production,
)
from app.domain.audit.entities import ACTOR_DIRECTOR, ACTOR_JUDGE, ACTOR_ORGANIZER
from app.domain.identity.caps import CAP_JUDGE_RESOLVE, CAP_JUDGE_REVIEW
from app.domain.identity.entities import InviteSession
from app.domain.identity.organizer import OrganizerSession
from app.domain.match.series import SeriesError
from app.domain.match.game_command import TYPE_FORFEIT, TYPE_PAUSE, TYPE_RESUME
from app.infrastructure.outbox.dispatcher import dispatch_pending
from app.infrastructure.persistence.unit_of_work import SqlAlchemyUnitOfWork
from app.infrastructure.security.session_token import parse_session_token
from app.application.commands.server_hold import (
    break_broadcast,
    cancel_match,
    pause_server,
    resume_server,
    return_broadcast,
)
from app.presentation.http.deps.director_auth import (
    DirectorAuthError,
    RequireDirector,
    RequireServerPause,
    authorize_director_control,
)
from app.presentation.http.deps.invite_auth import require_match_caps
from app.presentation.http.deps.organizer_auth import RequireOrganizer
from app.presentation.http.middleware.correlation import get_correlation_id

router = APIRouter(prefix="/api/v1/matches", tags=["matches"])


class CreateMatchBody(BaseModel):
    tournament_id: str | None = None
    match_id: str | None = None
    game_server_id: str | None = None
    webhook_secret: str | None = None
    map_name: str | None = None
    game_endpoint_url: str | None = Field(
        default=None,
        description="Fake/Bridge base URL, e.g. http://127.0.0.1:27099",
    )


class CommandBody(BaseModel):
    command_id: str | None = None
    reason: str | None = None
    losing_team: str | None = None  # forfeit only: team_a | team_b


class ResolveBody(BaseModel):
    action: str  # continue | forfeit
    version: int
    losing_team: str | None = None


class AssignServerBody(BaseModel):
    server_id: str
    force: bool = Field(
        default=False,
        description="Steal server from another match (local smoke / rebind)",
    )


class StartLiveBody(BaseModel):
    server_id: str | None = Field(
        default=None,
        description="Optional game-server id; auto-picks srv_local / free Bridge if omitted",
    )


class JoinListExtraBody(BaseModel):
    steam_id: str
    label: str | None = None


class JoinListStaffBody(BaseModel):
    steam_id: str
    label: str | None = None


class JoinListTeamsBody(BaseModel):
    team_a_id: str
    team_b_id: str


class JoinListDuelBody(BaseModel):
    duel: int


class ServerSteamBody(BaseModel):
    steam_id: str = Field(min_length=1, max_length=80)


class JoinListPairBody(BaseModel):
    player_a_id: str
    player_b_id: str


class ProductionPatchBody(BaseModel):
    desired_scene: str | None = None
    desired_stream: str | None = None


class OverlayOverrideBody(BaseModel):
    team_a_name: str | None = None
    team_b_name: str | None = None
    score_team_a: int | None = None
    score_team_b: int | None = None
    map: str | None = None
    round: int | None = None
    judge_banner: str | None = None
    player_cards_mode: str | None = None
    auto_mvp: bool | None = None
    overlay_delay_seconds: float | None = None
    hide_mvp: bool | None = None
    clear: bool = False


class OverlayFxBody(BaseModel):
    """Lab / director: inject ephemeral overlay FX (round win, bomb, …)."""

    kind: str | None = Field(
        default=None,
        description="round_win | bomb_* | kill | ace",
    )
    side: str | None = Field(default=None, description="team_a|team_b|ct|t for round_win")
    site: int | None = None
    round: int | None = Field(default=None, ge=0)
    timer_sec: int | None = Field(default=None, ge=1)
    has_kit: bool | None = None
    mvp_name: str | None = None
    mvp_reason: str | None = None
    mvp_steam_id: str | None = None
    attacker_name: str | None = None
    victim_name: str | None = None
    weapon: str | None = None
    headshot: bool | None = None
    clear: bool = False


class ScoreSyncBody(BaseModel):
    """Organizer force scoreboard: from CS2 server (default) or manual values."""

    from_server: bool = Field(
        default=True,
        description="True = GetSnapshot с игрового сервера; False = поля ниже",
    )
    score_team_a: int | None = Field(default=None, ge=0)
    score_team_b: int | None = Field(default=None, ge=0)
    round: int | None = Field(default=None, ge=0)

@router.post("")
def post_match(body: CreateMatchBody, _session: RequireOrganizer) -> dict[str, Any]:
    try:
        with SqlAlchemyUnitOfWork() as uow:
            match = create_match(
                uow,
                tournament_id=body.tournament_id,
                match_id=body.match_id,
                game_server_id=body.game_server_id,
                webhook_secret=body.webhook_secret,
                map_name=body.map_name,
                game_endpoint_url=body.game_endpoint_url,
            )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return match.to_public_dict()


@router.get("/{match_id}")
def get_match(match_id: str) -> dict[str, Any]:
    with SqlAlchemyUnitOfWork() as uow:
        match = uow.matches.get(match_id)
        if match is None:
            raise HTTPException(status_code=404, detail="match not found")
        pub = match.to_public_dict()
        tournament = uow.tournaments.get(match.tournament_id)
        delay = None
        if tournament is not None:
            raw = tournament.settings_json.get("configured_broadcast_delay_seconds")
            if isinstance(raw, (int, float)):
                delay = int(raw)
            elif isinstance(raw, str) and raw.strip().isdigit():
                delay = int(raw.strip())
        pub["configured_broadcast_delay_seconds"] = delay
        return pub


@router.get("/{match_id}/join-list")
def get_match_join_list_endpoint(
    match_id: str,
    _session: RequireDirector,
) -> dict[str, Any]:
    """Organizer or director: who the server would let in."""
    try:
        with SqlAlchemyUnitOfWork() as uow:
            return get_match_join_list(uow, match_id=match_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{match_id}/join-list/extras")
def post_match_join_list_extra(
    match_id: str,
    body: JoinListExtraBody,
    _session: RequireOrganizer,
) -> dict[str, Any]:
    try:
        with SqlAlchemyUnitOfWork() as uow:
            return add_allowlist_extra(
                uow,
                match_id=match_id,
                steam_raw=body.steam_id,
                label=body.label,
            )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except AllowlistError as exc:
        status = 409 if exc.code == "steam_duplicate" else 400
        raise HTTPException(status_code=status, detail=exc.message) from exc


@router.post("/{match_id}/join-list/staff")
def post_match_join_list_staff(
    match_id: str,
    body: JoinListStaffBody,
    _session: RequireOrganizer,
) -> dict[str, Any]:
    try:
        with SqlAlchemyUnitOfWork() as uow:
            return add_tournament_staff(
                uow,
                match_id=match_id,
                steam_raw=body.steam_id,
                label=body.label,
            )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except AllowlistError as exc:
        status = 409 if exc.code == "steam_duplicate" else 400
        raise HTTPException(status_code=status, detail=exc.message) from exc


@router.post("/{match_id}/join-list/staff/remove")
def post_match_join_list_staff_remove(
    match_id: str,
    body: JoinListStaffBody,
    _session: RequireOrganizer,
) -> dict[str, Any]:
    try:
        with SqlAlchemyUnitOfWork() as uow:
            return remove_tournament_staff(
                uow,
                match_id=match_id,
                steam_raw=body.steam_id,
            )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except AllowlistError as exc:
        raise HTTPException(status_code=400, detail=exc.message) from exc


@router.post("/{match_id}/join-list/teams")
def post_match_join_list_teams(
    match_id: str,
    body: JoinListTeamsBody,
    _session: RequireDirector,
) -> dict[str, Any]:
    try:
        with SqlAlchemyUnitOfWork() as uow:
            return choose_door_teams(
                uow,
                match_id=match_id,
                team_a_id=body.team_a_id,
                team_b_id=body.team_b_id,
                correlation_id=get_correlation_id() or None,
            )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except AllowlistError as exc:
        status = 409 if exc.code == "map_live" else 400
        raise HTTPException(status_code=status, detail=exc.message) from exc


@router.post("/{match_id}/join-list/duel")
def post_match_join_list_duel(
    match_id: str,
    body: JoinListDuelBody,
    _session: RequireDirector,
) -> dict[str, Any]:
    try:
        with SqlAlchemyUnitOfWork() as uow:
            return select_duel_number(uow, match_id=match_id, duel=body.duel)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except AllowlistError as exc:
        raise HTTPException(status_code=400, detail=exc.message) from exc


@router.post("/{match_id}/join-list/pair")
def post_match_join_list_pair(
    match_id: str,
    body: JoinListPairBody,
    _session: RequireDirector,
) -> dict[str, Any]:
    try:
        with SqlAlchemyUnitOfWork() as uow:
            return confirm_duel_pair(
                uow,
                match_id=match_id,
                player_a_id=body.player_a_id,
                player_b_id=body.player_b_id,
                correlation_id=get_correlation_id() or None,
            )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except AllowlistError as exc:
        status = 409 if exc.code in {"map_live", "rounds"} else 400
        raise HTTPException(status_code=status, detail=exc.message) from exc


@router.post("/{match_id}/join-list/open-teams")
def post_match_join_list_open_teams(
    match_id: str,
    _session: RequireDirector,
) -> dict[str, Any]:
    try:
        with SqlAlchemyUnitOfWork() as uow:
            return open_team_door(
                uow,
                match_id=match_id,
                correlation_id=get_correlation_id() or None,
            )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except AllowlistError as exc:
        status = 409 if exc.code in {"map_live", "rounds"} else 400
        raise HTTPException(status_code=status, detail=exc.message) from exc


@router.post("/{match_id}/join-list/apply")
def post_match_join_list_apply(
    match_id: str,
    _session: RequireDirector,
) -> dict[str, Any]:
    try:
        with SqlAlchemyUnitOfWork() as uow:
            return apply_match_allowlist(
                uow,
                match_id=match_id,
                correlation_id=get_correlation_id() or None,
            )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except AllowlistError as exc:
        raise HTTPException(status_code=400, detail=exc.message) from exc


@router.post("/{match_id}/start")
def post_match_start(match_id: str, _session: RequireOrganizer) -> dict[str, Any]:
    """Fake/admin start — marks match live without CS2 DS (CI / Alpha)."""
    try:
        with SqlAlchemyUnitOfWork() as uow:
            result = start_match_fake(
                uow,
                match_id=match_id,
                correlation_id=get_correlation_id() or None,
            )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except MatchStartError as exc:
        raise HTTPException(status_code=400, detail=exc.message) from exc
    except ProductionConflict as exc:
        raise HTTPException(status_code=400, detail=exc.message) from exc
    dispatch_pending()
    return result


@router.post("/{match_id}/reopen")
def post_match_reopen(match_id: str, _session: RequireOrganizer) -> dict[str, Any]:
    """Open a cancelled, finished, or forfeited match again. Organizer only."""
    try:
        with SqlAlchemyUnitOfWork() as uow:
            result = reopen_match(
                uow,
                match_id=match_id,
                correlation_id=get_correlation_id() or None,
            )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except MatchStartError as exc:
        raise HTTPException(status_code=400, detail=exc.message) from exc
    return result


@router.post("/{match_id}/start-live")
def post_match_start_live(
    match_id: str,
    _session: RequireOrganizer,
    body: StartLiveBody = StartLiveBody(),
) -> dict[str, Any]:
    """Live start — Bridge/DS (auto-assign srv_local if match has no real server). TZ009."""
    try:
        with SqlAlchemyUnitOfWork() as uow:
            result = start_match_live(
                uow,
                match_id=match_id,
                server_id=body.server_id,
                correlation_id=get_correlation_id() or None,
            )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except MatchStartError as exc:
        raise HTTPException(status_code=400, detail=exc.message) from exc
    except ProductionConflict as exc:
        raise HTTPException(status_code=400, detail=exc.message) from exc
    dispatch_pending()
    return result


@router.get("/{match_id}/audit")
def get_match_audit(
    match_id: str,
    limit: int = 50,
) -> dict[str, Any]:
    """Match audit trail (newest first). Public read for director panel."""
    with SqlAlchemyUnitOfWork() as uow:
        match = uow.matches.get(match_id)
        if match is None:
            raise HTTPException(status_code=404, detail="match not found")
        items = uow.audit.list_for_match(match_id, limit=limit)
    return {"items": [e.to_public_dict() for e in items]}


@router.post("/{match_id}/staff-links")
def post_staff_links(match_id: str, _session: RequireOrganizer) -> dict[str, Any]:
    """Create judge + commentator invites and deep-link URLs for organizer."""
    try:
        with SqlAlchemyUnitOfWork() as uow:
            return create_match_staff_links(uow, match_id=match_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{match_id}/production")
def get_match_production(match_id: str) -> dict[str, Any]:
    try:
        with SqlAlchemyUnitOfWork() as uow:
            body = get_production(uow, match_id=match_id)
            uow.commit()
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return body


@router.get("/{match_id}/health")
def get_match_health_endpoint(match_id: str) -> dict[str, Any]:
    """Match component health aggregate (platform/agent/obs/overlay/game/broadcast)."""
    try:
        with SqlAlchemyUnitOfWork() as uow:
            body = get_match_health(uow, match_id=match_id)
            uow.commit()
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return body


@router.patch("/{match_id}/production")
def patch_match_production(
    match_id: str,
    body: ProductionPatchBody,
    _session: RequireDirector,
) -> dict[str, Any]:
    try:
        with SqlAlchemyUnitOfWork() as uow:
            result = patch_production(
                uow,
                match_id=match_id,
                desired_scene=body.desired_scene,
                desired_stream=body.desired_stream,
                correlation_id=get_correlation_id() or None,
            )
            uow.commit()
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ProductionConflict as exc:
        raise HTTPException(status_code=400, detail=exc.message) from exc
    dispatch_pending()
    return result


@router.get("/{match_id}/overlay")
def get_match_overlay(match_id: str) -> dict[str, Any]:
    """Current overlay.snapshot (full state, DB-backed version)."""
    with SqlAlchemyUnitOfWork() as uow:
        message = get_overlay_message(uow, match_id)
        if message is None:
            raise HTTPException(status_code=404, detail="match not found")
        uow.commit()
    return message


@router.post("/{match_id}/overlay/override")
def post_overlay_override(
    match_id: str,
    body: OverlayOverrideBody,
    _session: RequireDirector,
) -> dict[str, Any]:
    """Manual overlay override (director). Never talks to OBS."""
    patch = body.model_dump(exclude_none=True, exclude={"clear"})
    try:
        with SqlAlchemyUnitOfWork() as uow:
            message = apply_overlay_override(
                uow,
                match_id=match_id,
                patch=patch if not body.clear else None,
                clear=body.clear,
                correlation_id=get_correlation_id() or None,
            )
            uow.commit()
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    dispatch_pending()
    return message


@router.post("/{match_id}/overlay/fx")
def post_overlay_fx(
    match_id: str,
    body: OverlayFxBody,
    _session: RequireDirector,
) -> dict[str, Any]:
    """Inject or clear ephemeral FX on overlay (lab / smoke). Pushes via WS."""
    try:
        with SqlAlchemyUnitOfWork() as uow:
            message = apply_overlay_fx(
                uow,
                match_id=match_id,
                kind=body.kind,
                side=body.side,
                site=body.site,
                round_number=body.round,
                timer_sec=body.timer_sec,
                has_kit=body.has_kit,
                mvp_name=body.mvp_name,
                mvp_reason=body.mvp_reason,
                mvp_steam_id=body.mvp_steam_id,
                attacker_name=body.attacker_name,
                victim_name=body.victim_name,
                weapon=body.weapon,
                headshot=body.headshot,
                clear=body.clear,
                correlation_id=get_correlation_id() or None,
            )
            uow.commit()
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    dispatch_pending()
    return message


class SeriesBody(BaseModel):
    action: str
    action_id: str = Field(min_length=1, max_length=64)
    expected_version: int | None = None
    maps: list[str] | None = None
    winner: str | None = None
    by: str | None = None
    side: str | None = None
    mark: str | None = None
    player_a_name: str | None = None
    player_a_id: str | None = None
    player_a_steam: str | None = None
    player_b_name: str | None = None
    player_b_id: str | None = None
    player_b_steam: str | None = None
    marks: list[str] | None = None


def _series_bearer(authorization: str | None) -> str:
    if not authorization:
        raise HTTPException(status_code=401, detail="missing Authorization bearer")
    scheme, _, value = authorization.partition(" ")
    if scheme.lower() != "bearer" or not value.strip():
        raise HTTPException(status_code=401, detail="invalid Authorization bearer")
    return value.strip()


def _series_actor(principal: OrganizerSession | InviteSession) -> tuple[str, str | None]:
    if isinstance(principal, OrganizerSession):
        return ACTOR_ORGANIZER, None
    if principal.role == "judge":
        return ACTOR_JUDGE, principal.invite_id
    return ACTOR_DIRECTOR, principal.invite_id


def _invite_still_live(session: InviteSession) -> None:
    with SqlAlchemyUnitOfWork() as uow:
        invite = uow.invites.get(session.invite_id)
    if invite is None or invite.is_revoked():
        raise HTTPException(status_code=401, detail="invite revoked")


def authorize_series_writer(
    authorization: str | None,
    match_id: str,
    action: str,
) -> OrganizerSession | InviteSession:
    raw = _series_bearer(authorization)
    try:
        principal = authorize_director_control(raw, match_id)
    except DirectorAuthError as exc:
        principal = None
        director_error: DirectorAuthError | None = exc
    else:
        director_error = None
    if isinstance(principal, OrganizerSession):
        return principal
    if isinstance(principal, InviteSession):
        _invite_still_live(principal)
        return principal
    # A broken login is not a missing judge right. Only a real judge session
    # may undo a round or reset a duel that has not started.
    if action in {"void", "reset"}:
        try:
            session = parse_session_token(raw)
        except ValueError as exc:
            if director_error is not None:
                raise HTTPException(
                    status_code=director_error.status, detail=director_error.message
                ) from exc
            raise HTTPException(status_code=401, detail="invalid session") from exc
        if session.requires_match(match_id) and session.has_cap(CAP_JUDGE_REVIEW):
            _invite_still_live(session)
            return session
    if director_error is not None and director_error.status != 403:
        raise HTTPException(status_code=director_error.status, detail=director_error.message)
    raise HTTPException(status_code=403, detail=f"missing capabilities: {CAP_JUDGE_REVIEW}")


@router.post("/{match_id}/series")
def post_series(
    match_id: str,
    body: SeriesBody,
    authorization: Annotated[str | None, Header()] = None,
) -> dict[str, Any]:
    """Duel card. Judge may only undo a round or reset a duel that has not started its map."""
    principal = authorize_series_writer(authorization, match_id, body.action)
    actor_type, actor_id = _series_actor(principal)
    try:
        with SqlAlchemyUnitOfWork() as uow:
            result = apply_series_action(
                uow,
                match_id=match_id,
                action=body.action,
                action_id=body.action_id.strip(),
                expected_version=body.expected_version,
                actor_type=actor_type,
                actor_id=actor_id,
                correlation_id=get_correlation_id() or None,
                maps=body.maps,
                winner=body.winner,
                by=body.by,
                side=body.side,
                mark=body.mark,
                player_a_name=body.player_a_name,
                player_a_id=body.player_a_id,
                player_a_steam=body.player_a_steam,
                player_b_name=body.player_b_name,
                player_b_id=body.player_b_id,
                player_b_steam=body.player_b_steam,
                marks=body.marks,
            )
            uow.commit()
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except SeriesConflict as exc:
        raise HTTPException(status_code=409, detail=exc.code) from exc
    except SeriesError as exc:
        detail = " ".join(exc.reasons) if exc.reasons else exc.code
        raise HTTPException(status_code=400, detail=detail) from exc
    dispatch_pending()
    return result


@router.post("/{match_id}/score-sync")
def post_score_sync(
    match_id: str,
    body: ScoreSyncBody,
    _session: RequireOrganizer,
) -> dict[str, Any]:
    """Organizer: pull score/round from CS2 (default) or set manually; push overlay."""
    try:
        with SqlAlchemyUnitOfWork() as uow:
            result = sync_match_scoreboard(
                uow,
                match_id=match_id,
                from_server=body.from_server,
                score_team_a=body.score_team_a,
                score_team_b=body.score_team_b,
                round_number=body.round,
                correlation_id=get_correlation_id() or None,
            )
            uow.commit()
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    dispatch_pending()
    return result


@router.get("/{match_id}/snapshot")
def get_match_platform_snapshot(match_id: str, _session: RequireOrganizer) -> dict[str, Any]:
    """Platform view of match (not live CS2 snapshot)."""
    with SqlAlchemyUnitOfWork() as uow:
        match = uow.matches.get(match_id)
    if match is None:
        raise HTTPException(status_code=404, detail="match not found")
    pub = match.to_public_dict()
    return {
        "match_id": pub["id"],
        "server_id": pub["game_server_id"],
        "map": pub["map"],
        "round": pub["round"],
        "score": pub["score"],
        "phase": pub["phase"],
        "paused": pub["actual_paused"],
        "last_sequence": pub["last_sequence"],
        "reconcile_needed": pub["reconcile_needed"],
        "source": "platform",
    }


@router.get("/{match_id}/demos")
def get_match_demos(match_id: str, _session: RequireOrganizer) -> dict[str, Any]:
    with SqlAlchemyUnitOfWork() as uow:
        match = uow.matches.get(match_id)
        if match is None:
            raise HTTPException(status_code=404, detail="match not found")
        items = [d.to_public_dict() for d in uow.demos.list_for_match(match_id)]
    return {"match_id": match_id, "items": items}


@router.post("/{match_id}/assign-server")
def post_assign_server(
    match_id: str,
    body: AssignServerBody,
    _session: RequireOrganizer,
) -> dict[str, Any]:
    try:
        with SqlAlchemyUnitOfWork() as uow:
            match = assign_server_to_match(
                uow,
                match_id=match_id,
                server_id=body.server_id,
                force=body.force,
            )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RegistryConflict as exc:
        raise HTTPException(status_code=409, detail=exc.message) from exc
    return match.to_public_dict()


@router.post("/{match_id}/reconcile")
def post_reconcile(match_id: str, _session: RequireOrganizer) -> dict[str, Any]:
    """Same as score-sync from_server: GetSnapshot + overlay rebuild."""
    try:
        with SqlAlchemyUnitOfWork() as uow:
            result = sync_match_scoreboard(
                uow,
                match_id=match_id,
                from_server=True,
                correlation_id=get_correlation_id() or None,
            )
            uow.commit()
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    dispatch_pending()
    return result


def _issue(match_id: str, command_type: str, body: CommandBody) -> dict[str, Any]:
    payload: dict[str, Any] = {}
    if body.reason:
        payload["reason"] = body.reason
    if command_type == TYPE_FORFEIT:
        if body.losing_team not in {"team_a", "team_b"}:
            raise HTTPException(
                status_code=400,
                detail="losing_team must be team_a or team_b",
            )
        payload["losing_team"] = body.losing_team

    try:
        with SqlAlchemyUnitOfWork() as uow:
            return issue_match_command(
                uow,
                match_id=match_id,
                command_type=command_type,
                payload=payload,
                command_id=body.command_id,
                correlation_id=get_correlation_id() or None,
            )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{match_id}/commands/pause")
def post_pause(
    match_id: str,
    _session: RequireOrganizer,
    body: CommandBody | None = None,
) -> dict[str, Any]:
    return _issue(match_id, TYPE_PAUSE, body or CommandBody())


@router.post("/{match_id}/commands/resume")
def post_resume(
    match_id: str,
    _session: RequireOrganizer,
    body: CommandBody | None = None,
) -> dict[str, Any]:
    return _issue(match_id, TYPE_RESUME, body or CommandBody())


def _server_hold(match_id: str, action: str) -> dict[str, Any]:
    runner = {
        "pause": pause_server,
        "resume": resume_server,
        "break": break_broadcast,
        "return": return_broadcast,
    }[action]
    try:
        with SqlAlchemyUnitOfWork() as uow:
            return runner(
                uow,
                match_id=match_id,
                correlation_id=get_correlation_id() or None,
            )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{match_id}/server/pause")
def post_server_pause(
    match_id: str,
    _session: RequireServerPause,
) -> dict[str, Any]:
    return _server_hold(match_id, "pause")


@router.post("/{match_id}/server/resume")
def post_server_resume(
    match_id: str,
    _session: RequireServerPause,
) -> dict[str, Any]:
    return _server_hold(match_id, "resume")


@router.post("/{match_id}/server/break")
def post_server_break(
    match_id: str,
    _session: RequireDirector,
) -> dict[str, Any]:
    return _server_hold(match_id, "break")


@router.post("/{match_id}/server/return")
def post_server_return(
    match_id: str,
    _session: RequireDirector,
) -> dict[str, Any]:
    return _server_hold(match_id, "return")


@router.post("/{match_id}/server/cancel")
def post_server_cancel(
    match_id: str,
    session: RequireDirector,
) -> dict[str, Any]:
    actor_type, actor_id = _series_actor(session)
    try:
        with SqlAlchemyUnitOfWork() as uow:
            return cancel_match(
                uow,
                match_id=match_id,
                actor_type=actor_type,
                actor_id=actor_id,
                correlation_id=get_correlation_id() or None,
            )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{match_id}/server/remove")
def post_server_remove(
    match_id: str,
    body: ServerSteamBody,
    _session: RequireDirector,
) -> dict[str, Any]:
    return _server_door(match_id, body.steam_id, remove_from_server)


@router.post("/{match_id}/server/restore")
def post_server_restore(
    match_id: str,
    body: ServerSteamBody,
    _session: RequireDirector,
) -> dict[str, Any]:
    return _server_door(match_id, body.steam_id, return_to_server)


def _server_door(match_id: str, steam_id: str, runner: Any) -> dict[str, Any]:
    try:
        with SqlAlchemyUnitOfWork() as uow:
            return runner(
                uow,
                match_id=match_id,
                steam_raw=steam_id,
                correlation_id=get_correlation_id() or None,
            )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except AllowlistError as exc:
        raise HTTPException(status_code=400, detail=exc.message) from exc


@router.post("/{match_id}/commands/forfeit")
def post_forfeit(
    match_id: str, body: CommandBody, _session: RequireOrganizer
) -> dict[str, Any]:
    return _issue(match_id, TYPE_FORFEIT, body)


@router.post("/{match_id}/judge/review-request")
def post_review_request(
    match_id: str,
    _session: Annotated[InviteSession, Depends(require_match_caps(CAP_JUDGE_REVIEW))],
) -> dict[str, Any]:
    try:
        with SqlAlchemyUnitOfWork() as uow:
            match = request_review(
                uow,
                match_id=match_id,
                correlation_id=get_correlation_id() or None,
            )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except JudgeConflict as exc:
        raise HTTPException(status_code=409, detail=exc.message) from exc
    dispatch_pending()
    return match.to_public_dict()


@router.post("/{match_id}/judge/review-cancel")
def post_review_cancel(
    match_id: str,
    _session: Annotated[InviteSession, Depends(require_match_caps(CAP_JUDGE_REVIEW))],
) -> dict[str, Any]:
    try:
        with SqlAlchemyUnitOfWork() as uow:
            match = cancel_review(uow, match_id=match_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except JudgeConflict as exc:
        raise HTTPException(status_code=409, detail=exc.message) from exc
    dispatch_pending()
    return match.to_public_dict()


@router.post("/{match_id}/judge/review-resolve")
def post_review_resolve(
    match_id: str,
    body: ResolveBody,
    _session: Annotated[InviteSession, Depends(require_match_caps(CAP_JUDGE_RESOLVE))],
) -> dict[str, Any]:
    try:
        with SqlAlchemyUnitOfWork() as uow:
            result = resolve_review(
                uow,
                match_id=match_id,
                action=body.action,
                expected_version=body.version,
                losing_team=body.losing_team,
                correlation_id=get_correlation_id() or None,
            )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except JudgeConflict as exc:
        raise HTTPException(status_code=409, detail=exc.message) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    dispatch_pending()
    return result
