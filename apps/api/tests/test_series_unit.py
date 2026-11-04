"""Duel series rules and the map-score hold."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

import pytest

from app.domain.match.apply import apply_game_event
from app.domain.match.entities import MATCH_LIVE, Match
from app.domain.match.reconcile import apply_snapshot_to_match
from app.domain.match.series import (
    SeriesError,
    add_round,
    arm_duel,
    ban_maps,
    check_duel_start,
    count_server_round,
    duel_controls_due,
    spectator_targets,
    declare_rounds,
    dismiss_pending,
    duel_score,
    empty,
    assign_duel,
    finish_map,
    overlay_block,
    reset_duel,
    set_players,
    set_side,
    start_map,
    void_last_round,
    window_due,
    windows,
)
from app.domain.overlay.merge_policy import merge_overlay_data

MAPS = [
    "de_mirage",
    "de_dust2",
    "de_inferno",
    "de_nuke",
    "de_ancient",
    "de_anubis",
    "de_vertigo",
    "cs_office",
]


def _pool(series: dict) -> list[str]:
    return [row["name"] for row in series["maps"] if row["state"] == "pool"]


def _play_window(series: dict, winner: str, loser: str, tag: str, take: int) -> dict:
    series = add_round(series, winner=winner, action_id=f"{tag}a").series
    series = add_round(series, winner=winner, action_id=f"{tag}b").series
    series = add_round(series, winner=loser, action_id=f"{tag}c").series
    due = window_due(series)
    assert due is not None
    assert due["by"] == winner
    assert due["count"] == take
    picked = _pool(series)[:take]
    return ban_maps(series, by=winner, maps=picked, action_id=f"{tag}ban").series


def _arm_duel(series: dict, tag: str, first: int, second: int) -> dict:
    series = _play_window(series, "a", "b", f"{tag}w1", first)
    series = _play_window(series, "b", "a", f"{tag}w2", second)
    series = add_round(series, winner="a", action_id=f"{tag}r7").series
    due = window_due(series)
    if due is not None:
        series = ban_maps(
            series, by=due["by"], maps=_pool(series)[: due["count"]], action_id=f"{tag}b7"
        ).series
    else:
        with pytest.raises(SeriesError) as caught:
            ban_maps(series, by="a", maps=_pool(series)[:1], action_id=f"{tag}noban")
        assert caught.value.code == "bans_not_due"
    assert window_due(series) is None
    series = set_side(series, side="ct", action_id=f"{tag}side").series
    return series


def _close_duel(series: dict, tag: str, first: int, second: int) -> dict:
    series = _arm_duel(series, tag, first, second)
    started = start_map(series, action_id=f"{tag}start")
    assert started.zero_map_score is True
    assert started.series["phase"] == "map"
    return started.series


def test_a_workshop_line_keeps_its_number_and_a_bad_one_is_refused() -> None:
    lines = [f"{name} {3000000000 + index}" for index, name in enumerate(MAPS)]
    series = empty(lines)
    assert series["maps"][0] == {
        "name": "de_mirage",
        "state": "pool",
        "workshop_id": "3000000000",
    }
    assert "workshop_id" not in empty(MAPS)["maps"][0]
    block = overlay_block(series)
    assert block is not None
    assert "workshop_id" not in block["maps"][0]
    with pytest.raises(SeriesError) as bad:
        empty([*MAPS[:7], "aim_custom " + ("1" * 21)])
    assert bad.value.code == "workshop"
    with pytest.raises(SeriesError) as words:
        empty([*MAPS[:7], "aim_custom abc"])
    assert words.value.code == "map_name"
    with pytest.raises(SeriesError) as same:
        empty([f"{name} 3000000001" for name in MAPS])
    assert same.value.code == "workshop"


def test_window_table() -> None:
    assert windows(1) == ((3, 2), (6, 3), (7, 2))
    assert windows(2) == ((3, 2), (6, 2), (7, 2))
    assert windows(3) == ((3, 2), (6, 2), (7, 1))
    assert windows(1, pool=7) == ((3, 3), (6, 2), (7, 1))
    assert windows(2, pool=7) == ((3, 3), (6, 2))
    assert windows(3, pool=7) == ((3, 2), (6, 2))
    with pytest.raises(SeriesError) as other:
        windows(1, pool=6)
    assert other.value.code == "map_count"
    with pytest.raises(SeriesError) as short:
        empty(MAPS[:7])
    assert short.value.code == "map_count"


def test_a_stored_seven_map_series_keeps_the_old_packs() -> None:
    series = empty(MAPS)
    series["maps"] = series["maps"][:7]
    for index, winner in enumerate("aaa"):
        series = add_round(series, winner=winner, action_id=f"old{index}").series
    due = window_due(series)
    assert due is not None
    assert due["count"] == 3
    fresh = empty(MAPS)
    for index, winner in enumerate("aaa"):
        fresh = add_round(fresh, winner=winner, action_id=f"new{index}").series
    opened = window_due(fresh)
    assert opened is not None
    assert opened["count"] == 2
    assert fresh["maps"][-1]["name"] == "cs_office"
    played = [{"n": n, "winner": "a"} for n in range(1, 8)]
    closed = [
        {"duel": 2, "end": 3, "by": "a", "maps": ["de_mirage", "de_dust2", "de_inferno"]},
        {"duel": 2, "end": 6, "by": "a", "maps": ["de_nuke", "de_ancient"]},
    ]
    series["duel"] = 2
    series["rounds"] = played
    series["bans"] = closed
    assert window_due(series) is None
    fresh["duel"] = 2
    fresh["rounds"] = played
    fresh["bans"] = [
        {"duel": 2, "end": 3, "by": "a", "maps": ["de_mirage", "de_dust2"]},
        {"duel": 2, "end": 6, "by": "a", "maps": ["de_inferno", "de_nuke"]},
    ]
    again = window_due(fresh)
    assert again is not None
    assert again["end"] == 7
    assert again["count"] == 2
    broken = empty(MAPS)
    broken["maps"] = broken["maps"][:6]
    with pytest.raises(SeriesError) as bad:
        window_due(broken)
    assert bad.value.code == "map_count"
    assert overlay_block(broken) is None


def test_three_duels_each_leave_one_map() -> None:
    series = _close_duel(empty(MAPS), "d1", 2, 3)
    assert series["side_team"] == "a"
    assert sum(1 for row in series["maps"] if row["state"] == "chosen") == 1
    finished = finish_map(series, action_id="d1end")
    series = finished.series
    assert series["duel"] == 1
    assert series["slot"] is None
    assert series["phase"] == "duel"
    series = assign_duel(series, duel=2, action_id="pick2").series
    assert series["duel"] == 2
    assert series["phase"] == "duel"
    assert sum(1 for row in series["maps"] if row["state"] == "played") == 1
    assert len(_pool(series)) == 7

    series = _close_duel(series, "d2", 2, 2)
    assert sum(1 for row in series["maps"] if row["state"] == "chosen") == 1
    series = finish_map(series, action_id="d2end").series
    assert series["duel"] == 2
    assert series["slot"] is None
    series = assign_duel(series, duel=3, action_id="pick3").series
    assert series["duel"] == 3
    assert sum(1 for row in series["maps"] if row["state"] == "played") == 2

    series = _close_duel(series, "d3", 2, 2)
    assert sum(1 for row in series["maps"] if row["state"] == "chosen") == 1
    series = finish_map(series, action_id="d3end").series
    assert series["phase"] == "interview"
    assert series["duel"] == 3
    assert sum(1 for row in series["maps"] if row["state"] == "played") == 3


def test_extra_ban_and_early_start_are_refused() -> None:
    series = empty(MAPS)
    for index, winner in enumerate("aab"):
        series = add_round(series, winner=winner, action_id=f"r{index}").series
    with pytest.raises(SeriesError) as extra:
        ban_maps(series, by="a", maps=_pool(series)[:4], action_id="too-many")
    assert extra.value.code == "ban_count"
    with pytest.raises(SeriesError) as loser:
        ban_maps(series, by="b", maps=_pool(series)[:2], action_id="loser")
    assert loser.value.code == "banner"
    with pytest.raises(SeriesError) as early:
        start_map(series, action_id="early")
    assert early.value.code == "rounds"
    with pytest.raises(SeriesError) as nxt:
        add_round(series, winner="a", action_id="blocked")
    assert nxt.value.code == "bans_due"


def test_void_closed_window_returns_its_bans() -> None:
    series = empty(MAPS)
    for index, winner in enumerate("aab"):
        series = add_round(series, winner=winner, action_id=f"r{index}").series
    series = ban_maps(series, by="a", maps=_pool(series)[:2], action_id="ban").series
    assert len(_pool(series)) == 6
    series = void_last_round(series, action_id="void").series
    assert len(series["rounds"]) == 2
    assert series["bans"] == []
    assert len(_pool(series)) == 8
    assert series["notice"]["text"] == "раунд не засчитан"


def test_void_open_window_keeps_earlier_bans() -> None:
    series = empty(MAPS)
    for index, winner in enumerate("aab"):
        series = add_round(series, winner=winner, action_id=f"r{index}").series
    series = ban_maps(series, by="a", maps=_pool(series)[:2], action_id="ban").series
    series = add_round(series, winner="b", action_id="r3").series
    series = void_last_round(series, action_id="void").series
    assert len(series["rounds"]) == 3
    assert len(series["bans"]) == 1
    assert len(_pool(series)) == 6


def test_reset_before_map_restores_pool_and_refuses_after_start() -> None:
    series = _close_duel(empty(MAPS), "d1", 2, 3)
    with pytest.raises(SeriesError) as refused:
        reset_duel(series, action_id="nope")
    assert refused.value.code == "map_started"
    series = finish_map(series, action_id="end").series
    series = assign_duel(series, duel=2, action_id="pick2").series
    played = [row["name"] for row in series["maps"] if row["state"] == "played"]
    series = _play_window(series, "a", "b", "d2", 2)
    series = reset_duel(series, action_id="reset").series
    assert series["rounds"] == []
    assert series["bans"]
    assert all(ban["duel"] == 1 for ban in series["bans"])
    assert not any(row["state"] == "banned" for row in series["maps"])
    assert series["notice"]["text"] == "дуэль начинается заново"
    assert [row["name"] for row in series["maps"] if row["state"] == "played"] == played


def test_repeat_action_does_not_score_twice() -> None:
    first = add_round(empty(MAPS), winner="a", action_id="same")
    second = add_round(first.series, winner="b", action_id="same")
    assert second.duplicate is True
    assert second.series["version"] == first.series["version"]
    assert second.series["rounds"] == [{"n": 1, "winner": "a"}]


def test_overlay_block_hides_clicks_and_names_the_window() -> None:
    series = empty(MAPS)
    series = add_round(series, winner="a", action_id="r0").series
    block = overlay_block(series)
    assert block is not None
    assert "seen" not in block
    assert "pending" not in block
    assert block["score"] == {"a": 1, "b": 0}
    assert block["upcoming"]["count"] == 2
    assert block["marks"] == []
    assert block["due"] is None
    data = merge_overlay_data(
        match_public={"score": {"team_a": 0, "team_b": 0}, "series": series, "status": "live"},
        desired_scene="ingame",
    )
    assert data["series"]["score"]["a"] == 1
    assert "seen" not in data["series"]
    assert data["team_a"]["score"] == 0


def test_public_card_keeps_the_server_secret_off_the_overlay() -> None:
    series = empty(MAPS)
    series["seen"] = ["click-1"]
    match = Match(
        id="m_pub",
        tournament_id="t1",
        webhook_secret="do-not-leak",
        allowlist_extra=[{"steam_id": "76561198000000001"}],
        live_players=[{"steam_id": "76561198000000002", "name": "a"}],
        series=series,
    )
    pub = match.to_public_dict()
    blob = json.dumps(pub)
    assert "webhook_secret" not in pub
    assert "do-not-leak" not in blob
    assert "allowlist_extra" not in pub
    assert "live_players" not in pub
    merged = merge_overlay_data(match_public=pub, desired_scene="ingame")
    picture = json.dumps(merged["series"])
    assert "seen" not in merged["series"]
    assert "click-1" not in picture
    assert "do-not-leak" not in picture


def test_server_hint_is_cleared_by_a_counted_round_or_a_skip() -> None:
    series = empty(MAPS)
    series["pending"] = {"seq": 4}
    counted = add_round(series, winner="a", action_id="r1")
    assert counted.series["pending"] is None
    assert counted.series["rounds"] == [{"n": 1, "winner": "a"}]
    again = empty(MAPS)
    again["pending"] = {"seq": 4}
    version = again["version"]
    skipped = dismiss_pending(again, action_id="skip-1")
    assert skipped.series["pending"] is None
    assert skipped.series["rounds"] == []
    assert skipped.series["version"] == version + 1
    repeat = dismiss_pending(skipped.series, action_id="skip-1")
    assert repeat.duplicate is True


def test_old_server_hint_does_not_follow_the_next_duel() -> None:
    armed = _arm_duel(empty(MAPS), "d1", 2, 3)
    armed["pending"] = {"seq": 9}
    with pytest.raises(SeriesError) as caught:
        add_round(armed, winner="a", action_id="eighth")
    assert caught.value.code == "rounds_full"
    started = start_map(armed, action_id="go")
    assert started.series["pending"] is None
    finished = finish_map(started.series, action_id="done")
    assert finished.series["phase"] == "duel"
    assert finished.series["duel"] == 1
    assert finished.series["slot"] is None
    assert finished.series["pending"] is None

    fresh = empty(MAPS)
    fresh["pending"] = {"seq": 3}
    reset = reset_duel(fresh, action_id="again")
    assert reset.series["pending"] is None


def test_bad_map_name_is_refused() -> None:
    maps = list(MAPS)
    maps[0] = "de mirage"
    with pytest.raises(SeriesError) as caught:
        empty(maps)
    assert caught.value.code == "map_name"


@pytest.mark.parametrize("phase", ["deathmatch", "duel", "interview", "done"])
def test_server_events_do_not_touch_map_score_off_the_map(phase: str) -> None:
    match = Match(
        id="m1",
        tournament_id="t1",
        score_team_a=4,
        score_team_b=2,
        round_number=8,
        map_name="de_nuke",
        phase="live",
        status="live",
        version=3,
    )
    match.series = empty(MAPS)
    match.series["phase"] = phase

    ended = apply_game_event(
        match,
        event_type="round_end",
        sequence=1,
        payload={"round": 1, "map": "de_dust2", "score": {"team_a": 1, "team_b": 0}},
    )
    assert ended.applied
    assert ended.score_changed is False
    changed = apply_game_event(
        match,
        event_type="score_changed",
        sequence=2,
        payload={"round": 2, "score": {"team_a": 9, "team_b": 1}},
    )
    assert changed.applied
    snap = apply_snapshot_to_match(
        match,
        {
            "score": {"team_a": 12, "team_b": 3},
            "phase": "live",
            "round": 15,
            "map": "de_inferno",
            "paused": True,
            "last_sequence": 40,
            "completed": True,
        },
    )
    assert match.score_team_a == 4
    assert match.score_team_b == 2
    assert match.round_number == 8
    assert match.map_name == "de_nuke"
    assert match.phase == "live"
    assert match.status == "live"
    assert match.version == 4
    assert match.actual_paused is True
    assert match.last_sequence == 40
    assert "score" not in snap
    assert "status" not in snap
    assert match.series["version"] == 1
    if phase == "duel":
        assert match.series["pending"] == {"seq": 1}
    else:
        assert match.series.get("pending") is None


def test_map_phase_still_takes_the_server_score() -> None:
    match = Match(id="m1", tournament_id="t1", game_server_id="srv")
    match.series = empty(MAPS)
    match.series["phase"] = "map"
    result = apply_game_event(
        match,
        event_type="round_end",
        sequence=1,
        payload={"round": 1, "map": "de_mirage", "score": {"team_a": 1, "team_b": 0}},
        server_id="srv",
    )
    assert result.score_changed
    assert match.score_team_a == 1
    assert match.status == MATCH_LIVE
    assert match.map_name == "de_mirage"


def test_history_replaces_rounds_and_keeps_a_window_only_when_the_winner_stays() -> None:
    series = empty(MAPS)
    series["pending"] = {"seq": 4}
    told = declare_rounds(series, marks=["ct", "ct", "t"], action_id="h1")
    assert told.series["rounds"] == [
        {"n": 1, "winner": "a", "side": "ct"},
        {"n": 2, "winner": "a", "side": "ct"},
        {"n": 3, "winner": "b", "side": "t"},
    ]
    assert duel_score(told.series) == (2, 1)
    assert told.series["pending"] is None
    assert window_due(told.series)["by"] == "a"
    assert overlay_block(told.series)["marks"] == ["ct", "ct", "t"]
    again = declare_rounds(told.series, marks=["t", "t", "t"], action_id="h1")
    assert again.duplicate is True

    banned = ban_maps(
        told.series, by="a", maps=_pool(told.series)[:2], action_id="ban"
    ).series
    kept = declare_rounds(banned, marks=["ct", "ct", "t"], action_id="same-window")
    assert len(kept.series["bans"]) == 1
    longer = declare_rounds(banned, marks=["ct", "ct", "t", "ct"], action_id="four")
    assert len(longer.series["rounds"]) == 4
    assert len(longer.series["bans"]) == 1
    flipped = declare_rounds(banned, marks=["ct", "t", "t"], action_id="flip")
    assert flipped.series["bans"] == []
    assert len(_pool(flipped.series)) == 8
    assert window_due(flipped.series)["by"] == "b"

    with pytest.raises(SeriesError) as stepped:
        declare_rounds(told.series, marks=["ct", "ct", "t", "ct", "ct"], action_id="past")
    assert stepped.value.code == "bans_due"
    with pytest.raises(SeriesError) as too_long:
        declare_rounds(series, marks=["ct"] * 8, action_id="eight")
    assert too_long.value.code == "rounds_full"

    on_map = _close_duel(empty(MAPS), "d1", 2, 3)
    with pytest.raises(SeriesError) as started:
        declare_rounds(on_map, marks=[], action_id="late")
    assert started.value.code == "map_started"


def test_shortening_history_returns_later_bans() -> None:
    series = empty(MAPS)
    series = _play_window(series, "a", "b", "w1", 2)
    series = add_round(series, winner="a", action_id="r4").series
    series = add_round(series, winner="a", action_id="r5").series
    series = add_round(series, winner="b", action_id="r6").series
    series = ban_maps(series, by="a", maps=_pool(series)[:3], action_id="ban6").series
    assert len(series["bans"]) == 2
    short = declare_rounds(series, marks=["ct", "ct"], action_id="short")
    assert len(short.series["rounds"]) == 2
    assert short.series["bans"] == []
    assert len(_pool(short.series)) == 8
    assert window_due(short.series) is None


def test_player_steam_is_stored_and_stays_off_the_overlay() -> None:
    series = set_players(
        empty(MAPS),
        a={"name": "Левый", "steam_id": "76561198000000001"},
        b={"name": "Правый", "steam_id": ""},
        action_id="who",
    ).series
    assert series["players"]["a"]["steam_id"] == "76561198000000001"
    assert series["players"]["b"]["steam_id"] is None
    block = overlay_block(series)
    assert block is not None
    assert block["players"]["a"] == {"name": "Левый"}
    assert "76561198000000001" not in json.dumps(block)
    with pytest.raises(SeriesError) as bad:
        set_players(
            series,
            a={"name": "Левый", "steam_id": "nope"},
            b={"name": "Правый"},
            action_id="bad-steam",
        )
    assert bad.value.code == "player"


_NOW = datetime(2026, 11, 1, 12, 0, tzinfo=UTC)
_FRESH = _NOW - timedelta(seconds=5)
_CT = "76561198000000001"
_T = "76561198000000002"


def _on_server() -> list[dict]:
    return [
        {"name": "Левый", "steam_id": _CT, "side": "team_a"},
        {"name": "Правый", "steam_id": _T, "side": "team_b"},
        {"name": "Зритель", "steam_id": "76561198000000009", "side": "spec"},
    ]


def test_start_names_the_ct_player_as_left() -> None:
    check = check_duel_start(
        empty(MAPS),
        allowlist={_CT, _T},
        players=_on_server(),
        seen_at=_FRESH,
        now=_NOW,
    )
    assert check.ready is True
    assert check.pair is not None
    assert check.pair["a"]["steam_id"] == _CT
    assert check.pair["b"]["name"] == "Правый"


def test_stale_roster_and_a_third_human_are_refused() -> None:
    stale = check_duel_start(
        empty(MAPS),
        allowlist={_CT, _T},
        players=_on_server(),
        seen_at=_NOW - timedelta(seconds=21),
        now=_NOW,
    )
    assert stale.ready is False
    assert stale.reasons == ("Нет свежего состава.",)
    extra = _on_server() + [{"name": "Лишний", "steam_id": "76561198000000003", "side": "team_a"}]
    crowded = check_duel_start(
        empty(MAPS),
        allowlist={_CT, _T, "76561198000000003"},
        players=extra,
        seen_at=_FRESH,
        now=_NOW,
    )
    assert crowded.ready is False
    assert any("двое" in reason for reason in crowded.reasons)
    assert any("Лишний" in reason for reason in crowded.reasons)


def test_a_player_without_steam_or_outside_the_roster_is_refused() -> None:
    bot = [
        {"name": "Бот", "steam_id": None, "side": "team_a"},
        {"name": "Правый", "steam_id": _T, "side": "team_b"},
    ]
    missing = check_duel_start(
        empty(MAPS), allowlist={_T}, players=bot, seen_at=_FRESH, now=_NOW
    )
    assert any("Бот" in reason for reason in missing.reasons)
    stranger = [
        {"name": "Чужой", "steam_id": _CT, "side": "team_a"},
        {"name": "Правый", "steam_id": _T, "side": "team_b"},
    ]
    outside = check_duel_start(
        empty(MAPS), allowlist={_T}, players=stranger, seen_at=_FRESH, now=_NOW
    )
    assert any("Чужой" in reason and "составе" in reason for reason in outside.reasons)


def test_a_hanging_ban_window_and_a_started_map_refuse_the_start() -> None:
    waiting = empty(MAPS)
    waiting = add_round(waiting, winner="a", action_id="w1").series
    waiting = add_round(waiting, winner="a", action_id="w2").series
    waiting = add_round(waiting, winner="b", action_id="w3").series
    due = check_duel_start(
        waiting, allowlist={_CT, _T}, players=_on_server(), seen_at=_FRESH, now=_NOW
    )
    assert due.reasons == ("Сначала баны.",)
    playing = _close_duel(empty(MAPS), "map", 2, 3)
    closed = check_duel_start(
        playing, allowlist={_CT, _T}, players=_on_server(), seen_at=_FRESH, now=_NOW
    )
    assert closed.reasons == ("Сейчас дуэль не идёт.",)


def test_the_same_pair_does_not_reset_and_another_pair_is_refused() -> None:
    armed = arm_duel(
        empty(MAPS),
        allowlist={_CT, _T},
        players=_on_server(),
        seen_at=_FRESH,
        now=_NOW,
        action_id="arm",
    ).series
    assert armed["counting"] is True
    wrote = count_server_round(
        armed,
        sequence=4,
        phase="freeze",
        winner="team_a",
        ct_steams=[_CT],
        tech_paused=False,
    )
    assert wrote.wrote is True
    scored = armed
    again = arm_duel(
        scored,
        allowlist={_CT, _T},
        players=_on_server(),
        seen_at=_FRESH,
        now=_NOW,
        action_id="arm-again",
    )
    assert again.duplicate is True
    assert len(scored["rounds"]) == 1
    swapped = [
        {"name": "Правый", "steam_id": _T, "side": "team_a"},
        {"name": "Левый", "steam_id": _CT, "side": "team_b"},
    ]
    with pytest.raises(SeriesError) as refused:
        arm_duel(
            scored,
            allowlist={_CT, _T},
            players=swapped,
            seen_at=_FRESH,
            now=_NOW,
            action_id="swap",
        )
    assert refused.value.reasons == ["Сначала перезапуск."]
    wiped = declare_rounds(scored, marks=[], action_id="wipe").series
    assert wiped["counting"] is True
    assert wiped["rounds"] == []


def test_map_start_map_end_and_reset_disarm() -> None:
    ready = _arm_duel(empty(MAPS), "off", 2, 3)
    ready["counting"] = True
    started = start_map(ready, action_id="go")
    assert started.series["counting"] is False
    started.series["counting"] = True
    finished = finish_map(started.series, action_id="end")
    assert finished.series["counting"] is False
    armed = arm_duel(
        empty(MAPS),
        allowlist={_CT, _T},
        players=_on_server(),
        seen_at=_FRESH,
        now=_NOW,
        action_id="arm2",
    ).series
    restarted = reset_duel(armed, action_id="reset")
    assert restarted.series["counting"] is False
    assert restarted.series["players"]["a"] is None


def test_void_keeps_the_arm() -> None:
    armed = arm_duel(
        empty(MAPS),
        allowlist={_CT, _T},
        players=_on_server(),
        seen_at=_FRESH,
        now=_NOW,
        action_id="arm3",
    ).series
    wrote = count_server_round(
        armed,
        sequence=4,
        phase="freeze",
        winner="team_a",
        ct_steams=[_CT],
        tech_paused=False,
    )
    assert wrote.wrote is True
    scored = armed
    undone = void_last_round(scored, action_id="void").series
    assert undone["counting"] is True
    assert undone["rounds"] == []


def _armed() -> dict:
    return arm_duel(
        empty(MAPS),
        allowlist={_CT, _T},
        players=_on_server(),
        seen_at=_FRESH,
        now=_NOW,
        action_id="arm-count",
    ).series


def test_an_armed_duel_counts_a_live_round_for_the_ct_player() -> None:
    series = _armed()
    effect = count_server_round(
        series,
        sequence=3,
        phase="freeze",
        winner="team_a",
        ct_steams=[_CT],
        tech_paused=False,
    )
    assert effect.wrote is True
    assert effect.pause is False
    assert series["rounds"] == [{"n": 1, "winner": "a", "side": "ct", "seq": 3}]
    assert series["pending"] is None
    warmup = count_server_round(
        series,
        sequence=4,
        phase="warmup",
        winner="team_a",
        ct_steams=[_CT],
        tech_paused=False,
    )
    assert warmup.wrote is False
    assert len(series["rounds"]) == 1
    other = count_server_round(
        series,
        sequence=5,
        phase="freeze",
        winner="team_b",
        ct_steams=["76561198000000009"],
        tech_paused=False,
    )
    assert other.wrote is False
    assert series["pending"] == {"seq": 5}
    with pytest.raises(SeriesError) as caught:
        add_round(series, winner="a", action_id="hand")
    assert caught.value.code == "counting"


def test_a_closed_window_pauses_and_the_seventh_round_moves_the_pair() -> None:
    series = _armed()
    for seq, winner in ((1, "team_a"), (2, "team_a"), (3, "team_b")):
        effect = count_server_round(
            series,
            sequence=seq,
            phase="freeze",
            winner=winner,
            ct_steams=[_CT],
            tech_paused=False,
        )
    assert effect.pause is True
    assert effect.wrote is True
    assert len(series["rounds"]) == 3
    fourth = count_server_round(
        series,
        sequence=4,
        phase="freeze",
        winner="team_a",
        ct_steams=[_CT],
        tech_paused=False,
    )
    assert fourth.wrote is False
    assert fourth.pause is True
    assert len(series["rounds"]) == 3
    played = _play_window(empty(MAPS), "a", "b", "c1", 2)
    played = _play_window(played, "b", "a", "c2", 3)
    played = set_players(
        played,
        a={"name": "Левый", "steam_id": _CT},
        b={"name": "Правый", "steam_id": _T},
        action_id="who",
    ).series
    played["counting"] = True
    seventh = count_server_round(
        played,
        sequence=20,
        phase="live",
        winner="team_a",
        ct_steams=[_CT],
        tech_paused=False,
    )
    assert seventh.wrote is True
    assert seventh.spec_pair is True
    assert len(played["rounds"]) == 7
    eighth = count_server_round(
        played,
        sequence=21,
        phase="live",
        winner="team_a",
        ct_steams=[_CT],
        tech_paused=False,
    )
    assert eighth.wrote is False
    assert eighth.spec_pair is False
    assert played.get("pending") is None


def test_history_blocks_rounds_that_were_already_seen() -> None:
    series = _armed()
    edited = declare_rounds(series, marks=["ct"], action_id="hist", seen_seq=8).series
    assert edited["count_after_seq"] == 8
    late = count_server_round(
        edited,
        sequence=8,
        phase="freeze",
        winner="team_b",
        ct_steams=[_CT],
        tech_paused=False,
    )
    assert late.wrote is False
    assert len(edited["rounds"]) == 1
    fresh = count_server_round(
        edited,
        sequence=9,
        phase="freeze",
        winner="team_b",
        ct_steams=[_CT],
        tech_paused=False,
    )
    assert fresh.wrote is True
    assert len(edited["rounds"]) == 2


def test_spectator_list_is_extras_until_the_seventh_round() -> None:
    series = set_players(
        empty(MAPS),
        a={"name": "Левый", "steam_id": _CT},
        b={"name": "Правый", "steam_id": _T},
        action_id="who",
    ).series
    extras = spectator_targets(
        series,
        _on_server() + [{"name": "Лишний", "steam_id": "76561198000000003", "side": "team_b"}],
    )
    assert extras == ["76561198000000003"]
    series["rounds"] = [{"n": n, "winner": "a"} for n in range(1, 8)]
    assert spectator_targets(series, _on_server()) == [_CT, _T]


def test_a_judge_pause_and_a_round_without_a_phase_do_not_score() -> None:
    series = _armed()
    held = count_server_round(
        series,
        sequence=2,
        phase="freeze",
        winner="team_a",
        ct_steams=[_CT],
        tech_paused=True,
    )
    assert held.wrote is False
    assert series["rounds"] == []
    assert series["pending"] == {"seq": 2}
    blind = count_server_round(
        series,
        sequence=3,
        phase=None,
        winner="team_a",
        ct_steams=[_CT],
        tech_paused=False,
    )
    assert blind.wrote is False
    assert series["rounds"] == []


def test_only_a_server_seventh_asks_for_spectators() -> None:
    series = _armed()
    assert duel_controls_due(series) == (False, False)
    series["rounds"] = [
        {"n": n, "winner": "a", "side": "ct"} for n in range(1, 8)
    ]
    series["bans"] = [
        {"duel": 1, "end": 3, "by": "a", "maps": ["de_mirage"]},
        {"duel": 1, "end": 6, "by": "a", "maps": ["de_dust2"]},
        {"duel": 1, "end": 7, "by": "a", "maps": ["de_inferno"]},
    ]
    assert duel_controls_due(series) == (False, False)
    series["rounds"][-1]["seq"] = 30
    assert duel_controls_due(series) == (True, True)
    series["counting"] = False
    assert duel_controls_due(series) == (False, False)
