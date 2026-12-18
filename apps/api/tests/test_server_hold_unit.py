"""Server pause, break, and who is allowed to press them."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from app.application.commands.create_match import create_match
from app.application.commands.create_tournament_draft import create_tournament_draft
from app.application.commands.get_match_join_list import (
    AllowlistError,
    remove_from_server,
    staff_of,
)
from app.application.commands.manage_teams import create_player, create_team
from app.application.commands.server_hold import (
    break_broadcast,
    cancel_match,
    hold_command_id,
    pause_server,
    resume_server,
)
from app.domain.identity.caps import CAP_COMMENTATOR_WATCH, CAP_DIRECTOR_CONTROL, CAP_JUDGE_REVIEW, CAP_OVERLAY_READ
from app.domain.identity.entities import InviteSession
from app.domain.identity.organizer import OrganizerSession
from app.domain.production.entities import AGENT_CONNECTED, SCENE_BREAK, SCENE_WAITING, SCENE_WINNER
from app.infrastructure.adapters.cs2.command_client import CommandAck
from app.infrastructure.security.session_token import issue_session_token
from app.presentation.http.deps.director_auth import DirectorAuthError, authorize_director_control, authorize_server_pause
from tests.fakes import InMemoryUnitOfWork


class _Net:
    def __init__(self, status: str = "confirmed") -> None:
        self.ids: list[str] = []
        self.status = status

    def send(self, **kwargs):  # type: ignore[no-untyped-def]
        self.ids.append(kwargs["command_id"])
        ok = self.status == "confirmed"
        return CommandAck(
            http_status=200,
            ack_status=self.status,
            error=None if ok else "down",
            result={"paused": ok} if ok else None,
        )


def _match(uow: InMemoryUnitOfWork):
    return create_match(
        uow,
        match_id="m_hold",
        game_endpoint_url="http://127.0.0.1:27099",
    )


def test_a_second_pause_does_not_send_until_the_game_resumes() -> None:
    uow = InMemoryUnitOfWork()
    match = _match(uow)
    net = _Net()
    first = pause_server(uow, match_id=match.id, transport=net)
    second = pause_server(uow, match_id=match.id, transport=net)
    assert first["confirmed"] is True
    assert second["confirmed"] is True
    assert net.ids == [hold_command_id("pause", match.id, 0)]
    assert len(hold_command_id("pause", match.id, 0)) <= 36

    resume_server(uow, match_id=match.id, transport=net)
    third = pause_server(uow, match_id=match.id, transport=net)
    assert third["confirmed"] is True
    assert net.ids[0] != net.ids[-1]
    assert net.ids[-1] == hold_command_id("pause", match.id, 1)


def test_a_failed_pause_does_not_change_the_picture() -> None:
    uow = InMemoryUnitOfWork()
    match = _match(uow)
    body = break_broadcast(uow, match_id=match.id, transport=_Net("failed"))
    assert body["confirmed"] is False
    assert body["scene"] is None
    picture = uow.production.get(match.id)
    assert picture is not None
    assert picture.desired_scene == SCENE_WAITING


def test_a_break_pauses_and_only_claims_the_picture_when_the_agent_is_there() -> None:
    uow = InMemoryUnitOfWork()
    match = _match(uow)
    quiet = break_broadcast(uow, match_id=match.id, transport=_Net())
    assert quiet["confirmed"] is True
    assert quiet["paused"] is True
    assert quiet["scene"] == SCENE_BREAK
    assert quiet["scene_live"] is False
    picture = uow.production.get(match.id)
    assert picture is not None
    assert picture.desired_scene == SCENE_BREAK

    picture.agent_status = AGENT_CONNECTED
    uow.production.save(picture)
    # The pause is already confirmed, so the break does not send it again.
    net = _Net()
    live = break_broadcast(uow, match_id=match.id, transport=net)
    assert net.ids == []
    assert live["scene_live"] is True


def _invite(role: str, caps: frozenset[str], match_id: str = "m_hold") -> str:
    session = InviteSession(
        invite_id=f"inv_{role}",
        match_id=match_id,
        role=role,
        caps=caps,
        expires_at=datetime.now(UTC) + timedelta(hours=1),
    )
    return issue_session_token(session)


def test_the_judge_may_pause_and_the_commentator_may_not() -> None:
    judge = _invite("judge", frozenset({CAP_JUDGE_REVIEW}))
    got = authorize_server_pause(judge, "m_hold")
    assert got.has_cap(CAP_JUDGE_REVIEW)
    with pytest.raises(DirectorAuthError) as scene:
        authorize_director_control(judge, "m_hold")
    assert scene.value.status == 403

    commentator = _invite(
        "commentator",
        frozenset({CAP_COMMENTATOR_WATCH, CAP_OVERLAY_READ}),
    )
    with pytest.raises(DirectorAuthError) as refused:
        authorize_server_pause(commentator, "m_hold")
    assert refused.value.status == 403

    director = _invite("director", frozenset({CAP_DIRECTOR_CONTROL}))
    assert isinstance(authorize_server_pause(director, "m_hold"), InviteSession)
    assert isinstance(authorize_director_control(director, "m_hold"), InviteSession)


class _Trace:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []

    def send(self, **kwargs):  # type: ignore[no-untyped-def]
        self.calls.append((kwargs["command_type"], dict(kwargs.get("payload") or {})))
        return CommandAck(http_status=200, ack_status="confirmed", error=None, result={"ok": True})


def test_cancel_has_no_winner_and_a_second_press_does_nothing() -> None:
    uow = InMemoryUnitOfWork()
    match = _match(uow)
    match.score_team_a = 4
    match.score_team_b = 2
    player = "76561198000000022"
    match.live_players = [
        {"name": "Игрок", "steam_id": player, "side": "team_a"},
        {"name": "Бот", "steam_id": None, "side": "team_b"},
    ]
    uow.matches.save(match)
    net = _Trace()
    first = cancel_match(
        uow,
        match_id=match.id,
        actor_type="director",
        transport=net,
    )
    assert first["winner"] is None
    assert first["duplicate"] is False
    assert first["match"]["status"] == "cancelled"
    assert first["match"]["score"] == {"team_a": 4, "team_b": 2}
    assert first["scene"] == SCENE_WINNER
    picture = uow.production.get(match.id)
    assert picture is not None
    assert picture.desired_scene == SCENE_WINNER
    kinds = [kind for kind, _payload in net.calls]
    assert "PauseMatch" in kinds
    spec = [payload for kind, payload in net.calls if kind == "MoveToSpectator"]
    assert spec == [{"steam_ids": [player]}]
    sent = len(net.calls)
    again = cancel_match(uow, match_id=match.id, actor_type="director", transport=net)
    assert again["duplicate"] is True
    assert again["winner"] is None
    assert again["scene"] == SCENE_WINNER
    assert len(net.calls) == sent


def test_resume_after_cancel_does_not_unpause() -> None:
    uow = InMemoryUnitOfWork()
    match = _match(uow)
    cancel_match(uow, match_id=match.id, actor_type="director", transport=_Net())
    net = _Net()
    with pytest.raises(ValueError, match="паузу снять нельзя"):
        resume_server(uow, match_id=match.id, transport=net)
    assert net.ids == []


def test_a_kick_keeps_the_staff_list_and_refuses_a_bot() -> None:
    uow = InMemoryUnitOfWork()
    tid = create_tournament_draft(uow, name="Cup")["tournament_id"]
    alpha = create_team(uow, tournament_id=tid, name="Alpha")
    player = create_player(
        uow,
        tournament_id=tid,
        team_id=alpha.id,
        nickname="Игрок",
        steam_id="76561198000000031",
    )
    staff = "76561198000000032"
    tour = uow.tournaments.get(tid)
    assert tour is not None
    tour.settings_json = {"staff": [{"steam_id": staff, "label": "режиссёр"}]}
    uow.tournaments.save(tour)
    match = create_match(
        uow,
        tournament_id=tid,
        match_id="m_kick",
        game_endpoint_url="http://127.0.0.1:27099",
    )
    match.allowlist_extra = [{"steam_id": player.steam_id or "", "label": "игрок"}]
    match.live_players = [
        {"name": "Игрок", "steam_id": "76561198000000031", "side": "team_a"},
        {"name": "Бот", "steam_id": None, "side": "team_b"},
    ]
    uow.matches.save(match)
    with pytest.raises(AllowlistError) as bot:
        remove_from_server(uow, match_id=match.id, steam_raw="BOT")
    assert bot.value.code == "steam"
    net = _Trace()
    body = remove_from_server(
        uow,
        match_id=match.id,
        steam_raw=staff,
        transport=net,
    )
    assert staff not in body["steam_ids"]
    assert "76561198000000031" in body["steam_ids"]
    assert staff_of(uow.tournaments.get(tid))[0]["steam_id"] == staff
    assert net.calls[-1][0] == "SetPlayerAllowlist"
    assert staff not in net.calls[-1][1]["steam_ids"]
    kept = uow.matches.get(match.id)
    assert kept is not None and staff in (kept.kicked_steam_ids or [])
    assert uow.players.get(player.id) is not None
    lonely = create_match(
        uow,
        tournament_id=tid,
        match_id="m_lonely",
        game_endpoint_url="http://127.0.0.1:27099",
    )
    quiet = _Trace()
    alone = remove_from_server(uow, match_id=lonely.id, steam_raw=staff, transport=quiet)
    assert quiet.calls == []
    assert alone["ack_status"] == "empty"
    assert staff_of(uow.tournaments.get(tid))[0]["steam_id"] == staff


def test_organizer_may_pause_any_match() -> None:
    from app.infrastructure.security.organizer_token import issue_organizer_token

    token, _session = issue_organizer_token()
    got = authorize_server_pause(token, "m_other")
    assert isinstance(got, OrganizerSession)
