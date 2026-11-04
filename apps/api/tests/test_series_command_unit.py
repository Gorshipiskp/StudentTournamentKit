"""Series card writes the column, the audit row, and the overlay."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from app.application.commands.apply_series import SeriesConflict, apply_series_action
from app.application.commands.create_match import create_match
from app.application.commands.ingest_cs2_event import control_command_id, ingest_cs2_event
from app.domain.audit.entities import ACTION_SERIES
from app.domain.game_server.entities import GameServer
from app.domain.match.series import SeriesError, empty
from app.infrastructure.adapters.cs2.command_client import CommandAck
from tests.fakes import InMemoryUnitOfWork
from tests.test_series_unit import MAPS, _arm_duel


def test_round_click_is_idempotent_and_a_stale_version_is_refused() -> None:
    uow = InMemoryUnitOfWork()
    match = create_match(uow, match_id="m_series")
    opened = apply_series_action(
        uow,
        match_id=match.id,
        action="open",
        action_id="open-1",
        expected_version=None,
        actor_type="organizer",
        maps=MAPS,
    )
    version = opened["match"]["series"]["version"]
    scored = apply_series_action(
        uow,
        match_id=match.id,
        action="round",
        action_id="r1",
        expected_version=version,
        actor_type="organizer",
        winner="a",
    )
    assert scored["match"]["series"]["rounds"] == [{"n": 1, "winner": "a"}]
    again = apply_series_action(
        uow,
        match_id=match.id,
        action="round",
        action_id="r1",
        expected_version=1,
        actor_type="organizer",
        winner="b",
    )
    assert again["duplicate"] is True
    assert again["match"]["series"]["rounds"] == [{"n": 1, "winner": "a"}]
    with pytest.raises(SeriesConflict) as caught:
        apply_series_action(
            uow,
            match_id=match.id,
            action="round",
            action_id="r2",
            expected_version=version,
            actor_type="organizer",
            winner="b",
        )
    assert caught.value.code == "series_version"
    rows = uow.audit.list_for_match(match.id)
    assert rows[0].action == ACTION_SERIES
    assert rows[0].payload["kind"] == "round"
    assert "token" not in rows[0].payload


def test_start_map_zeros_platform_score_and_overlay_omits_clicks() -> None:
    uow = InMemoryUnitOfWork()
    match = create_match(uow, match_id="m_map", map_name="de_dust2")
    match.score_team_a = 8
    match.score_team_b = 3
    match.round_number = 11
    match.series = _arm_duel(empty(MAPS), "d1", 2, 3)
    uow.matches.save(match)
    with pytest.raises(SeriesError) as refused:
        apply_series_action(
            uow,
            match_id=match.id,
            action="start",
            action_id="start-1",
            expected_version=match.series["version"],
            actor_type="director",
            actor_id="inv_director",
        )
    assert refused.value.code == "door"
    kept = uow.matches.get(match.id)
    assert kept is not None
    assert kept.score_team_a == 8
    assert kept.series["phase"] == "duel"


def test_showing_a_workshop_map_leaves_the_series_alone() -> None:
    uow = InMemoryUnitOfWork()
    match = create_match(
        uow,
        match_id="m_show",
        map_name="de_dust2",
        game_endpoint_url="http://127.0.0.1:27099",
    )
    series = empty([f"{name} {3000000000 + index}" for index, name in enumerate(MAPS)])
    series["rounds"] = [{"n": 1, "winner": "a"}]
    match.series = series
    match.score_team_a = 4
    uow.matches.save(match)
    transport = _Recorder()
    shown = apply_series_action(
        uow,
        match_id=match.id,
        action="show_map",
        action_id="show-1",
        expected_version=series["version"],
        actor_type="director",
        transport=transport,
        maps=["de_nuke"],
    )
    assert shown["load"]["queued"] is True
    assert transport.calls == [
        ("LoadMatch", {"map": "de_nuke", "workshop_id": "3000000003", "hold": True}),
    ]
    assert transport.ids == ["show-1"]
    kept = uow.matches.get(match.id)
    assert kept is not None
    assert kept.score_team_a == 4
    assert kept.series["version"] == series["version"]
    assert kept.series["phase"] == "duel"
    assert kept.series["rounds"] == [{"n": 1, "winner": "a"}]
    for row in kept.series["maps"]:
        if row["name"] == "de_nuke":
            row["state"] = "banned"
    again = _Recorder()
    apply_series_action(
        uow,
        match_id=match.id,
        action="show_map",
        action_id="show-2",
        expected_version=kept.series["version"],
        actor_type="organizer",
        transport=again,
        maps=["de_nuke"],
    )
    assert again.calls[0][1]["workshop_id"] == "3000000003"
    assert again.calls[0][1]["hold"] is True
    assert again.ids != transport.ids
    same = _Recorder()
    repeated = apply_series_action(
        uow,
        match_id=match.id,
        action="show_map",
        action_id="show-1",
        expected_version=kept.series["version"],
        actor_type="organizer",
        transport=same,
        maps=["de_nuke"],
    )
    assert same.calls == []
    assert repeated["load"]["queued"] is True
    with pytest.raises(SeriesError) as missing:
        apply_series_action(
            uow,
            match_id=match.id,
            action="show_map",
            action_id="show-3",
            expected_version=kept.series["version"],
            actor_type="organizer",
            maps=["de_missing"],
        )
    assert missing.value.code == "map_name"


def test_start_map_sends_the_workshop_number_of_the_last_map() -> None:
    uow = InMemoryUnitOfWork()
    match = create_match(uow, match_id="m_workshop_start", map_name="de_dust2")
    series = _arm_duel(empty([f"{name} {3000000000 + index}" for index, name in enumerate(MAPS)]), "w", 2, 3)
    chosen = next(row for row in series["maps"] if row["state"] == "chosen")
    match.series = series
    match.game_endpoint_url = "http://127.0.0.1:27099"
    match.allowlist_extra = [{"steam_id": "76561198000000009", "label": "гость"}]
    uow.matches.save(match)
    transport = _Recorder()
    apply_series_action(
        uow,
        match_id=match.id,
        action="start",
        action_id="start-workshop",
        expected_version=series["version"],
        actor_type="director",
        transport=transport,
    )
    load = next(payload for kind, payload in transport.calls if kind == "LoadMatch")
    assert load["map"] == chosen["name"]
    assert load["workshop_id"] == chosen["workshop_id"]
    assert load["hold"] is True


def test_start_map_waits_for_the_wide_door() -> None:
    uow = InMemoryUnitOfWork()
    match = create_match(uow, match_id="m_map_ok", map_name="de_dust2")
    match.score_team_a = 8
    match.series = _arm_duel(empty(MAPS), "d1", 2, 3)
    match.game_endpoint_url = "http://127.0.0.1:27099"
    match.allowlist_extra = [{"steam_id": "76561198000000009", "label": "гость"}]
    uow.matches.save(match)
    transport = _Recorder()
    result = apply_series_action(
        uow,
        match_id=match.id,
        action="start",
        action_id="start-ok",
        expected_version=match.series["version"],
        actor_type="director",
        actor_id="inv_director",
        transport=transport,
    )
    assert result["match"]["series"]["phase"] == "map"
    assert result["match"]["score"] == {"team_a": 0, "team_b": 0}
    assert [call[0] for call in transport.calls] == ["SetPlayerAllowlist", "LoadMatch"]
    refused = _Recorder(status="failed")
    match2 = create_match(uow, match_id="m_map_no", map_name="de_dust2")
    match2.score_team_a = 4
    match2.series = _arm_duel(empty(MAPS), "d1b", 2, 3)
    match2.game_endpoint_url = "http://127.0.0.1:27099"
    match2.allowlist_extra = [{"steam_id": "76561198000000009", "label": "гость"}]
    uow.matches.save(match2)
    with pytest.raises(SeriesError) as caught:
        apply_series_action(
            uow,
            match_id=match2.id,
            action="start",
            action_id="start-no",
            expected_version=match2.series["version"],
            actor_type="director",
            transport=refused,
        )
    assert caught.value.code == "door"
    kept = uow.matches.get(match2.id)
    assert kept is not None
    assert kept.score_team_a == 4
    assert kept.series["phase"] == "duel"


def test_arm_remembers_the_pair_and_a_repeat_does_not_write_again() -> None:
    uow = InMemoryUnitOfWork()
    ct = "76561198000000001"
    t = "76561198000000002"
    uow.game_servers.add(GameServer(id="srv", last_heartbeat=datetime.now(UTC)))
    match = create_match(uow, match_id="m_arm", game_server_id="srv")
    opened = apply_series_action(
        uow,
        match_id=match.id,
        action="open",
        action_id="open-arm",
        expected_version=None,
        actor_type="organizer",
        maps=MAPS,
    )
    stored = uow.matches.get(match.id)
    assert stored is not None
    from app.application.commands.manage_teams import create_player, create_team

    alpha = create_team(uow, tournament_id=stored.tournament_id, name="Alpha")
    beta = create_team(uow, tournament_id=stored.tournament_id, name="Beta")
    left = create_player(
        uow, tournament_id=stored.tournament_id, team_id=alpha.id, nickname="Левый", steam_id=ct
    )
    right = create_player(
        uow, tournament_id=stored.tournament_id, team_id=beta.id, nickname="Правый", steam_id=t
    )
    stored.door_teams = [alpha.id, beta.id]
    stored.door_pair = [left.id, right.id]
    stored.door_duel = 1
    stored.allowlist_extra = [ct, t]
    stored.live_players = [
        {"name": "Левый", "steam_id": ct, "side": "team_a"},
        {"name": "Правый", "steam_id": t, "side": "team_b"},
    ]
    uow.matches.save(stored)
    armed = apply_series_action(
        uow,
        match_id=match.id,
        action="arm",
        action_id="arm-1",
        expected_version=opened["match"]["series"]["version"],
        actor_type="organizer",
    )
    series = armed["match"]["series"]
    assert series["counting"] is True
    assert series["players"]["a"]["steam_id"] == ct
    assert series["players"]["b"]["steam_id"] == t
    again = apply_series_action(
        uow,
        match_id=match.id,
        action="arm",
        action_id="arm-2",
        expected_version=series["version"],
        actor_type="organizer",
    )
    assert again["duplicate"] is True
    assert again["match"]["series"]["version"] == series["version"]


class _Recorder:
    def __init__(self, status: str = "confirmed") -> None:
        self.calls: list[tuple[str, dict]] = []
        self.ids: list[str] = []
        self.status = status

    def send(self, **kwargs):  # type: ignore[no-untyped-def]
        self.calls.append((kwargs["command_type"], dict(kwargs["payload"])))
        self.ids.append(kwargs["command_id"])
        return CommandAck(
            http_status=200,
            ack_status=self.status,
            error=None if self.status == "confirmed" else "spectators_not_moved",
            result={"applied": self.status == "confirmed"},
        )


def test_bench_moves_only_the_extra_player() -> None:
    uow = InMemoryUnitOfWork()
    ct = "76561198000000001"
    t = "76561198000000002"
    extra = "76561198000000003"
    match = create_match(uow, match_id="m_bench", game_server_id="srv")
    opened = apply_series_action(
        uow,
        match_id=match.id,
        action="open",
        action_id="open-bench",
        expected_version=None,
        actor_type="organizer",
        maps=MAPS,
    )
    named = apply_series_action(
        uow,
        match_id=match.id,
        action="players",
        action_id="players",
        expected_version=opened["match"]["series"]["version"],
        actor_type="organizer",
        player_a_name="Левый",
        player_a_steam=ct,
        player_b_name="Правый",
        player_b_steam=t,
    )
    stored = uow.matches.get(match.id)
    assert stored is not None
    stored.game_endpoint_url = "http://127.0.0.1:9"
    stored.live_players = [
        {"name": "Левый", "steam_id": ct, "side": "team_a"},
        {"name": "Правый", "steam_id": t, "side": "team_b"},
        {"name": "Лишний", "steam_id": extra, "side": "team_a"},
    ]
    uow.matches.save(stored)
    transport = _Recorder()
    moved = apply_series_action(
        uow,
        match_id=match.id,
        action="bench",
        action_id="bench-1",
        expected_version=named["match"]["series"]["version"],
        actor_type="organizer",
        transport=transport,
    )
    assert moved["duplicate"] is False
    assert transport.calls == [("MoveToSpectator", {"steam_ids": [extra]})]
    assert len(moved["match"]["series"]["rounds"]) == 0


def test_a_failed_spectator_move_keeps_the_seventh_round() -> None:
    uow = InMemoryUnitOfWork()
    ct = "76561198000000001"
    t = "76561198000000002"
    match = create_match(
        uow,
        match_id="m_seventh",
        game_server_id="srv",
        game_endpoint_url="http://127.0.0.1:9",
    )
    stored = uow.matches.get(match.id)
    assert stored is not None
    series = empty(MAPS)
    series["counting"] = True
    series["players"] = {
        "a": {"name": "Левый", "player_id": None, "steam_id": ct},
        "b": {"name": "Правый", "player_id": None, "steam_id": t},
    }
    series["rounds"] = [{"n": n, "winner": "a", "side": "ct"} for n in range(1, 7)]
    series["bans"] = [
        {"duel": 1, "end": 3, "by": "a", "maps": ["de_mirage", "de_dust2", "de_inferno"]},
        {"duel": 1, "end": 6, "by": "a", "maps": ["de_nuke", "de_ancient"]},
    ]
    for row in series["maps"]:
        if row["name"] in {"de_mirage", "de_dust2", "de_inferno", "de_nuke", "de_ancient"}:
            row["state"] = "banned"
    stored.series = series
    uow.matches.save(stored)
    transport = _Recorder("failed")
    ingest_cs2_event(
        uow,
        event_id="ev-7",
        sequence=1,
        server_id="srv",
        match_id=match.id,
        event_type="round_end",
        payload={
            "phase": "freeze",
            "winner": "team_a",
            "round": 7,
            "players": [
                {"name": "Левый", "steam_id": ct, "side": "team_a"},
                {"name": "Правый", "steam_id": t, "side": "team_b"},
            ],
        },
        transport=transport,
    )
    saved = uow.matches.get(match.id)
    assert saved is not None
    assert len(saved.series["rounds"]) == 7
    assert [kind for kind, _payload in transport.calls] == ["PauseMatch", "MoveToSpectator"]
    pause_id = control_command_id("pause", match.id, 1, saved.series["rounds"])
    spec_id = control_command_id("spec", match.id, 1, saved.series["rounds"])
    assert pause_id != spec_id
    assert transport.ids == [pause_id, spec_id]
    assert len(pause_id) <= 36 and len(spec_id) <= 36
    with pytest.raises(SeriesError) as missed:
        apply_series_action(
            uow,
            match_id=match.id,
            action="bench",
            action_id="bench-fail",
            expected_version=saved.series["version"],
            actor_type="organizer",
            transport=_Recorder("failed"),
        )
    assert missed.value.reasons == ["Не вышло перевести в наблюдатели."]
    assert len(uow.matches.get(match.id).series["rounds"]) == 7
    again = _Recorder()
    ingest_cs2_event(
        uow,
        event_id="ev-7",
        sequence=1,
        server_id="srv",
        match_id=match.id,
        event_type="round_end",
        payload={"phase": "freeze", "winner": "team_a", "round": 7},
        transport=again,
    )
    assert [kind for kind, _payload in again.calls] == ["PauseMatch", "MoveToSpectator"]
    assert again.ids == [pause_id, spec_id]
    assert len(uow.matches.get(match.id).series["rounds"]) == 7


def test_a_failed_pause_is_repeated_with_the_same_id_until_it_is_confirmed() -> None:
    uow = InMemoryUnitOfWork()
    ct = "76561198000000001"
    t = "76561198000000002"
    match = create_match(
        uow,
        match_id="m_pause",
        game_server_id="srv",
        game_endpoint_url="http://127.0.0.1:9",
    )
    stored = uow.matches.get(match.id)
    assert stored is not None
    series = empty(MAPS)
    series["counting"] = True
    series["players"] = {
        "a": {"name": "Левый", "player_id": None, "steam_id": ct},
        "b": {"name": "Правый", "player_id": None, "steam_id": t},
    }
    stored.series = series
    uow.matches.save(stored)
    failed = _Recorder("failed")
    players = [
        {"name": "Левый", "steam_id": ct, "side": "team_a"},
        {"name": "Правый", "steam_id": t, "side": "team_b"},
    ]
    for seq, winner in ((1, "team_a"), (2, "team_a"), (3, "team_b")):
        ingest_cs2_event(
            uow,
            event_id=f"ev-{seq}",
            sequence=seq,
            server_id="srv",
            match_id=match.id,
            event_type="round_end",
            payload={"phase": "freeze", "winner": winner, "round": seq, "players": players},
            transport=failed,
        )
    saved = uow.matches.get(match.id)
    assert saved is not None
    assert len(saved.series["rounds"]) == 3
    pause_id = control_command_id("pause", match.id, 1, saved.series["rounds"])
    assert len(pause_id) <= 36
    assert failed.ids == [pause_id]
    ingest_cs2_event(
        uow,
        event_id="ev-4",
        sequence=4,
        server_id="srv",
        match_id=match.id,
        event_type="round_end",
        payload={"phase": "freeze", "winner": "team_a", "round": 4, "players": players},
        transport=failed,
    )
    assert len(uow.matches.get(match.id).series["rounds"]) == 3
    assert failed.ids == [pause_id, pause_id]
    confirmed = _Recorder()
    ingest_cs2_event(
        uow,
        event_id="ev-4",
        sequence=4,
        server_id="srv",
        match_id=match.id,
        event_type="round_end",
        payload={"phase": "freeze", "winner": "team_a", "round": 4, "players": players},
        transport=confirmed,
    )
    assert confirmed.ids == [pause_id]
    quiet = _Recorder()
    ingest_cs2_event(
        uow,
        event_id="ev-4",
        sequence=4,
        server_id="srv",
        match_id=match.id,
        event_type="round_end",
        payload={"phase": "freeze", "winner": "team_a", "round": 4},
        transport=quiet,
    )
    assert quiet.ids == []
    assert len(uow.matches.get(match.id).series["rounds"]) == 3


def test_a_voided_window_pauses_again_and_the_id_fits_the_column() -> None:
    uow = InMemoryUnitOfWork()
    ct = "76561198000000001"
    t = "76561198000000002"
    match = create_match(
        uow,
        match_id="12345678-1234-1234-1234-123456789abc",
        game_server_id="srv",
        game_endpoint_url="http://127.0.0.1:9",
    )
    stored = uow.matches.get(match.id)
    assert stored is not None
    series = empty(MAPS)
    series["counting"] = True
    series["players"] = {
        "a": {"name": "Левый", "player_id": None, "steam_id": ct},
        "b": {"name": "Правый", "player_id": None, "steam_id": t},
    }
    stored.series = series
    uow.matches.save(stored)
    players = [
        {"name": "Левый", "steam_id": ct, "side": "team_a"},
        {"name": "Правый", "steam_id": t, "side": "team_b"},
    ]
    first = _Recorder()
    for seq, winner in ((1, "team_a"), (2, "team_a"), (3, "team_b")):
        ingest_cs2_event(
            uow,
            event_id=f"void-{seq}",
            sequence=seq,
            server_id="srv",
            match_id=match.id,
            event_type="round_end",
            payload={"phase": "freeze", "winner": winner, "round": seq, "players": players},
            transport=first,
        )
    closed = uow.matches.get(match.id)
    assert closed is not None
    assert len(first.ids) == 1
    assert len(first.ids[0]) <= 36
    apply_series_action(
        uow,
        match_id=match.id,
        action="void",
        action_id="void-the-window",
        expected_version=closed.series["version"],
        actor_type="organizer",
    )
    resumed = uow.matches.get(match.id)
    assert resumed is not None
    resumed.actual_paused = False
    uow.matches.save(resumed)
    replay = _Recorder()
    ingest_cs2_event(
        uow,
        event_id="void-replay",
        sequence=10,
        server_id="srv",
        match_id=match.id,
        event_type="round_end",
        payload={"phase": "freeze", "winner": "team_a", "round": 3, "players": players},
        transport=replay,
    )
    assert len(uow.matches.get(match.id).series["rounds"]) == 3
    assert len(replay.ids) == 1
    assert replay.ids[0] != first.ids[0]
    assert len(replay.ids[0]) <= 36


def test_a_replayed_seventh_round_moves_the_pair_under_a_new_id() -> None:
    uow = InMemoryUnitOfWork()
    ct = "76561198000000001"
    t = "76561198000000002"
    match = create_match(
        uow,
        match_id="abcdefab-1234-5678-9abc-def012345678",
        game_server_id="srv",
        game_endpoint_url="http://127.0.0.1:9",
    )
    stored = uow.matches.get(match.id)
    assert stored is not None
    series = empty(MAPS)
    series["counting"] = True
    series["players"] = {
        "a": {"name": "Левый", "player_id": None, "steam_id": ct},
        "b": {"name": "Правый", "player_id": None, "steam_id": t},
    }
    series["rounds"] = [
        {"n": n, "winner": "a", "side": "ct", "seq": n} for n in range(1, 7)
    ]
    series["bans"] = [
        {"duel": 1, "end": 3, "by": "a", "maps": ["de_mirage", "de_dust2"]},
        {"duel": 1, "end": 6, "by": "a", "maps": ["de_inferno", "de_nuke", "de_ancient"]},
    ]
    stored.series = series
    uow.matches.save(stored)
    players = [
        {"name": "Левый", "steam_id": ct, "side": "team_a"},
        {"name": "Правый", "steam_id": t, "side": "team_b"},
    ]
    payload = {
        "phase": "freeze",
        "winner": "team_a",
        "round": 7,
        "players": players,
    }
    first = _Recorder()
    ingest_cs2_event(
        uow,
        event_id="seventh",
        sequence=7,
        server_id="srv",
        match_id=match.id,
        event_type="round_end",
        payload=payload,
        transport=first,
    )
    saved = uow.matches.get(match.id)
    assert saved is not None
    assert len(saved.series["rounds"]) == 7
    pause_id = control_command_id("pause", match.id, 1, saved.series["rounds"])
    spec_id = control_command_id("spec", match.id, 1, saved.series["rounds"])
    assert first.ids == [pause_id, spec_id]
    assert pause_id != spec_id
    assert len(spec_id) <= 36
    apply_series_action(
        uow,
        match_id=match.id,
        action="void",
        action_id="void-seventh",
        expected_version=saved.series["version"],
        actor_type="organizer",
    )
    resumed = uow.matches.get(match.id)
    assert resumed is not None
    resumed.actual_paused = False
    uow.matches.save(resumed)
    replay = _Recorder()
    ingest_cs2_event(
        uow,
        event_id="seventh-again",
        sequence=20,
        server_id="srv",
        match_id=match.id,
        event_type="round_end",
        payload=payload,
        transport=replay,
    )
    played = uow.matches.get(match.id)
    assert played is not None
    assert len(played.series["rounds"]) == 7
    assert [kind for kind, _body in replay.calls] == ["PauseMatch", "MoveToSpectator"]
    assert replay.ids[0] != pause_id
    assert replay.ids[1] != spec_id
    assert len(replay.ids[1]) <= 36
