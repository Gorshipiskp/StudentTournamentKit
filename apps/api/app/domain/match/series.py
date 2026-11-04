"""Duel series rules. The map score on the match stays a separate field."""

from __future__ import annotations

import copy
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

_MAP_RE = re.compile(r"^[a-z0-9_]{2,32}$")
_WORKSHOP_RE = re.compile(r"^[0-9]{1,20}$")
_STEAM_RE = re.compile(r"^[0-9]{17}$")
_PHASES = frozenset({"deathmatch", "duel", "map", "interview", "done"})
_HOLD_PHASES = frozenset({"deathmatch", "duel", "interview", "done"})
_OT = ("none", "ot1", "ot2", "decider")
# Closed round of the window → how many maps the winner bans.
# Seven-map series already stored keep the old packs. New series are eight.
_WINDOWS_7: dict[int, tuple[tuple[int, int], ...]] = {
    1: ((3, 3), (6, 2), (7, 1)),
    2: ((3, 3), (6, 2)),
    3: ((3, 2), (6, 2)),
}
_WINDOWS_8: dict[int, tuple[tuple[int, int], ...]] = {
    1: ((3, 2), (6, 3), (7, 2)),
    2: ((3, 2), (6, 2), (7, 2)),
    3: ((3, 2), (6, 2), (7, 1)),
}
_REQUIRED = (
    "version",
    "phase",
    "duel",
    "maps",
    "players",
    "rounds",
    "bans",
    "side",
    "side_team",
    "ot",
    "notice",
    "seen",
)
_NOTICE_MS = 5000


class SeriesError(ValueError):
    def __init__(self, code: str, reasons: list[str] | None = None) -> None:
        self.code = code
        self.reasons = list(reasons or [])
        super().__init__(code)


_SNAPSHOT_MAX_AGE = timedelta(seconds=20)


@dataclass(frozen=True)
class DuelStartCheck:
    """Ready pair, or Russian reasons the start button can show."""

    ready: bool
    reasons: tuple[str, ...]
    pair: dict[str, dict[str, Any]] | None = None
    unchanged: bool = False


@dataclass(frozen=True)
class ServerRound:
    """What one server round-end did to an armed duel. The row is already in the series."""

    wrote: bool = False
    pause: bool = False
    spec_pair: bool = False


@dataclass(frozen=True)
class SeriesResult:
    series: dict[str, Any]
    duplicate: bool = False
    # Caller zeros the match score. This function does not touch the match row.
    zero_map_score: bool = False


def windows(duel: int, *, pool: int = 8) -> tuple[tuple[int, int], ...]:
    if pool == 7:
        table = _WINDOWS_7
    elif pool == 8:
        table = _WINDOWS_8
    else:
        raise SeriesError("map_count")
    try:
        return table[duel]
    except KeyError as exc:
        raise SeriesError("duel") from exc


def _windows_of(series: dict[str, Any]) -> dict[int, tuple[tuple[int, int], ...]]:
    maps = series.get("maps")
    count = len(maps) if isinstance(maps, list) else 0
    if count == 7:
        return _WINDOWS_7
    if count == 8:
        return _WINDOWS_8
    raise SeriesError("map_count")


def overlay_block(series: dict[str, Any] | None) -> dict[str, Any] | None:
    """Broadcast view. Action ids stay off the overlay."""
    if not isinstance(series, dict) or series.get("phase") not in _PHASES:
        return None
    try:
        score_a, score_b = duel_score(series)
    except SeriesError:
        return None
    due = None
    upcoming = None
    if series.get("phase") == "duel":
        try:
            due = window_due(series)
        except SeriesError:
            return None
        if due is None:
            played = len(series.get("rounds") or [])
            duel = series.get("duel")
            table = _windows_of(series)
            if duel in table:
                for end, count in table[duel]:
                    if played < end:
                        upcoming = {"end": end, "count": count, "left": end - played}
                        break
    players = series.get("players") if isinstance(series.get("players"), dict) else {}
    notice = series.get("notice")
    if isinstance(notice, dict) and isinstance(notice.get("text"), str) and notice["text"].strip():
        ttl = notice.get("ttl_ms")
        notice = {
            "text": notice["text"].strip(),
            "ttl_ms": ttl if isinstance(ttl, int) and ttl > 0 else _NOTICE_MS,
        }
    else:
        notice = None
    maps: list[dict[str, str]] = []
    for row in series.get("maps") or []:
        if isinstance(row, dict) and isinstance(row.get("name"), str) and isinstance(row.get("state"), str):
            maps.append({"name": row["name"], "state": row["state"]})
    return {
        "version": series.get("version") if isinstance(series.get("version"), int) else 0,
        "phase": series.get("phase"),
        "duel": series.get("duel"),
        "score": {"a": score_a, "b": score_b},
        "players": {
            "a": _public_person(players.get("a")),
            "b": _public_person(players.get("b")),
        },
        "maps": maps,
        "rounds_played": len(series.get("rounds") or []),
        "side": series.get("side") if series.get("side") in {"ct", "t"} else None,
        "side_team": series.get("side_team") if series.get("side_team") in {"a", "b"} else None,
        "marks": _marks(series),
        "ot": series.get("ot") if series.get("ot") in _OT else "none",
        "notice": notice,
        "due": due,
        "upcoming": upcoming,
    }


def open_series(
    series: dict[str, Any] | None,
    maps: list[str],
    *,
    action_id: str,
) -> SeriesResult:
    token = _action(action_id)
    if series is None:
        created = empty(maps)
        return _commit(created, token)
    current, token, replay = _begin(series, action_id)
    if replay:
        return replay
    if current["rounds"] or current["bans"] or current["phase"] in {"map", "interview", "done"}:
        raise SeriesError("phase")
    created = empty(maps)
    created["seen"] = list(current["seen"])
    created["version"] = current["version"]
    return _commit(created, token)


def note_server_round(series: dict[str, Any], sequence: int) -> bool:
    """Remember the last ignored round end. Does not change the duel or its version."""
    if series.get("phase") != "duel" or not isinstance(sequence, int) or sequence < 1:
        return False
    pending = series.get("pending")
    if isinstance(pending, dict) and pending.get("seq") == sequence:
        return False
    series["pending"] = {"seq": sequence}
    return True


def dismiss_pending(series: dict[str, Any], *, action_id: str) -> SeriesResult:
    current, token, replay = _begin(series, action_id)
    if replay:
        return replay
    if not isinstance(current.get("pending"), dict):
        return SeriesResult(series=current)
    current["pending"] = None
    return _commit(current, token)


def blocks_map_score(series: dict[str, Any] | None) -> bool:
    """True while server rounds must not overwrite the map score."""
    if not isinstance(series, dict):
        return False
    return series.get("phase") in _HOLD_PHASES


def empty(maps: list[str]) -> dict[str, Any]:
    names: list[str] = []
    seen_ids: list[str] = []
    rows: list[dict[str, str]] = []
    for raw in maps:
        token, workshop = _map_line(raw)
        if token in names:
            raise SeriesError("map_duplicate")
        if workshop is not None:
            if workshop in seen_ids:
                raise SeriesError("workshop")
            seen_ids.append(workshop)
        names.append(token)
        row = {"name": token, "state": "pool"}
        if workshop is not None:
            row["workshop_id"] = workshop
        rows.append(row)
    if len(names) != 8:
        raise SeriesError("map_count")
    return {
        "version": 1,
        "phase": "duel",
        "duel": 1,
        "maps": rows,
        "players": {"a": None, "b": None},
        "rounds": [],
        "bans": [],
        "side": None,
        "side_team": None,
        "ot": "none",
        "notice": None,
        "pending": None,
        "seen": [],
        "slot": 1,
    }


def duel_score(series: dict[str, Any]) -> tuple[int, int]:
    rounds = series.get("rounds")
    if not isinstance(rounds, list):
        raise SeriesError("series")
    a = 0
    b = 0
    for row in rounds:
        if not isinstance(row, dict):
            raise SeriesError("series")
        winner = row.get("winner")
        if winner == "a":
            a += 1
        elif winner == "b":
            b += 1
        else:
            raise SeriesError("series")
    return a, b


def window_due(series: dict[str, Any]) -> dict[str, Any] | None:
    """Closed window that still owes bans, or None."""
    duel = series.get("duel")
    rounds = series.get("rounds")
    bans = series.get("bans")
    table = _windows_of(series)
    if duel not in table or not isinstance(rounds, list) or not isinstance(bans, list):
        raise SeriesError("series")
    n = len(rounds)
    for end, count in table[duel]:
        if n < end:
            break
        if any(isinstance(ban, dict) and ban.get("duel") == duel and ban.get("end") == end for ban in bans):
            continue
        return {"end": end, "count": count, "by": _window_winner(series, end)}
    return None


def begin_deathmatch(series: dict[str, Any], *, action_id: str) -> SeriesResult:
    current, token, replay = _begin(series, action_id)
    if replay:
        return replay
    if current["phase"] != "deathmatch":
        if current["phase"] != "duel" or current["duel"] != 1 or current["rounds"] or current["bans"]:
            raise SeriesError("phase")
        current["phase"] = "deathmatch"
    current["pending"] = None
    return _commit(current, token)


def begin_duel(series: dict[str, Any], *, action_id: str) -> SeriesResult:
    current, token, replay = _begin(series, action_id)
    if replay:
        return replay
    if current["phase"] != "deathmatch":
        raise SeriesError("phase")
    current["phase"] = "duel"
    current["pending"] = None
    return _commit(current, token)


def set_players(
    series: dict[str, Any],
    *,
    a: dict[str, Any],
    b: dict[str, Any],
    action_id: str,
) -> SeriesResult:
    current, token, replay = _begin(series, action_id)
    if replay:
        return replay
    if current["phase"] not in {"duel", "deathmatch"}:
        raise SeriesError("phase")
    current["players"] = {"a": _person(a), "b": _person(b)}
    return _commit(current, token)


def add_round(series: dict[str, Any], *, winner: str, action_id: str) -> SeriesResult:
    current, token, replay = _begin(series, action_id)
    if replay:
        return replay
    if current["phase"] != "duel":
        raise SeriesError("phase")
    _require_slot(current)
    if current.get("counting"):
        raise SeriesError("counting")
    if winner not in {"a", "b"}:
        raise SeriesError("winner")
    if window_due(current) is not None:
        raise SeriesError("bans_due")
    if len(current["rounds"]) >= 7:
        raise SeriesError("rounds_full")
    current["rounds"].append({"n": len(current["rounds"]) + 1, "winner": winner})
    current["notice"] = None
    current["pending"] = None
    return _commit(current, token)


def count_server_round(
    series: dict[str, Any],
    *,
    sequence: int,
    phase: str | None,
    winner: str | None,
    ct_steams: list[str],
    tech_paused: bool,
) -> ServerRound:
    """Append one duel row from a server round, or leave a hint. No network."""
    if not isinstance(series, dict) or series.get("phase") != "duel":
        return ServerRound()
    if not _slot_is_open(series):
        return ServerRound()
    rounds = series.get("rounds")
    if not isinstance(rounds, list):
        return ServerRound()
    if not series.get("counting"):
        if len(rounds) >= 7:
            return ServerRound()
        note_server_round(series, sequence)
        return ServerRound()
    if not isinstance(sequence, int) or sequence < 1:
        return ServerRound()
    watermark = series.get("count_after_seq")
    if isinstance(watermark, int) and sequence <= watermark:
        return ServerRound()
    seen = [
        row.get("seq")
        for row in rounds
        if isinstance(row, dict) and isinstance(row.get("seq"), int)
    ]
    if sequence in seen or (seen and sequence <= max(seen)):
        return ServerRound()
    if len(rounds) >= 7:
        return ServerRound()
    if not isinstance(phase, str) or not phase.strip() or phase.strip() == "warmup":
        return ServerRound()
    if winner not in {"team_a", "team_b"}:
        return ServerRound()
    try:
        due = window_due(series) is not None
    except SeriesError:
        return ServerRound()
    if due:
        return ServerRound(pause=True)
    if tech_paused:
        note_server_round(series, sequence)
        return ServerRound()
    expected = _pair_steam(series, "a")
    if expected is None or ct_steams != [expected]:
        note_server_round(series, sequence)
        return ServerRound()
    rounds.append(
        {
            "n": len(rounds) + 1,
            "winner": "a" if winner == "team_a" else "b",
            "side": "ct" if winner == "team_a" else "t",
            "seq": sequence,
        }
    )
    series["pending"] = None
    series["notice"] = None
    series["version"] = int(series.get("version") or 0) + 1
    try:
        closed = window_due(series) is not None
    except SeriesError:
        closed = False
    seventh = len(rounds) >= 7
    return ServerRound(wrote=True, pause=closed or seventh, spec_pair=seventh)


def duel_controls_due(series: dict[str, Any] | None) -> tuple[bool, bool]:
    """Whether an armed duel still needs a pause, and whether the pair should sit out.

    The seventh row must have come from the server (it carries an event number).
    A hand-written history of seven does not move anyone by itself.
    """
    if not isinstance(series, dict) or series.get("phase") != "duel" or not series.get("counting"):
        return False, False
    rounds = series.get("rounds") if isinstance(series.get("rounds"), list) else []
    last = rounds[-1] if rounds else None
    seventh = (
        len(rounds) >= 7
        and isinstance(last, dict)
        and isinstance(last.get("seq"), int)
    )
    try:
        due = window_due(series) is not None
    except SeriesError:
        due = False
    return (due or seventh), seventh


def extra_side_names(series: dict[str, Any] | None, players: list[Any] | None) -> list[str]:
    """Names on CT or T who are not the named pair. No Steam ids."""
    if not isinstance(series, dict):
        return []
    pair = {steam for steam in (_pair_steam(series, "a"), _pair_steam(series, "b")) if steam}
    if len(pair) < 2:
        return []
    names: list[str] = []
    for row in players or []:
        if not isinstance(row, dict) or row.get("side") not in {"team_a", "team_b"}:
            continue
        steam = row.get("steam_id")
        steam_s = str(steam).strip() if steam is not None else ""
        if _STEAM_RE.fullmatch(steam_s) is None or steam_s in pair:
            continue
        name = str(row.get("name") or "").strip()
        if name:
            names.append(name)
    return names


def spectator_targets(series: dict[str, Any], players: list[Any] | None) -> list[str]:
    """Steam ids to move. After seven rounds, the pair. Before that, only extras."""
    if not isinstance(series, dict) or series.get("phase") not in {"duel", "deathmatch"}:
        raise SeriesError("phase")
    pair: list[str] = []
    for key in ("a", "b"):
        steam = _pair_steam(series, key)
        if steam is None:
            raise SeriesError("pair", ["Сначала назовите пару."])
        pair.append(steam)
    extras: list[str] = []
    for row in players or []:
        if not isinstance(row, dict) or row.get("side") not in {"team_a", "team_b"}:
            continue
        steam = row.get("steam_id")
        steam_s = str(steam).strip() if steam is not None else ""
        if _STEAM_RE.fullmatch(steam_s) is None or steam_s in pair or steam_s in extras:
            continue
        extras.append(steam_s)
    rounds = series.get("rounds") if isinstance(series.get("rounds"), list) else []
    if series.get("phase") == "duel" and len(rounds) >= 7:
        return pair
    if not extras:
        raise SeriesError("extras", ["Лишних на сторонах нет."])
    return extras


def check_duel_start(
    series: dict[str, Any],
    *,
    allowlist: set[str],
    players: list[Any],
    seen_at: datetime | None,
    now: datetime,
    named_steams: set[str] | None = None,
) -> DuelStartCheck:
    """Whether two allowlisted humans stand alone on CT and T. No network."""
    if not isinstance(series, dict) or series.get("phase") not in {"duel", "deathmatch"}:
        return DuelStartCheck(False, ("Сейчас дуэль не идёт.",))
    if not _slot_is_open(series):
        return DuelStartCheck(False, ("Сначала выберите номер дуэли.",))
    if named_steams is not None and len(named_steams) != 2:
        return DuelStartCheck(False, ("Сначала назовите двух игроков. Дверь ещё на обе команды.",))
    try:
        if series.get("phase") == "duel" and window_due(series) is not None:
            return DuelStartCheck(False, ("Сначала баны.",))
    except SeriesError:
        return DuelStartCheck(False, ("Сначала назовите восемь карт.",))
    if not _snapshot_fresh(seen_at, now):
        return DuelStartCheck(False, ("Нет свежего состава.",))

    rows = players if isinstance(players, list) else []
    on_side = [row for row in rows if isinstance(row, dict) and row.get("side") in {"team_a", "team_b"}]
    reasons: list[str] = []
    ready_ct: dict[str, Any] | None = None
    ready_t: dict[str, Any] | None = None
    names: list[str] = []
    crowded = False
    for row in on_side:
        name = str(row.get("name") or "").strip() or "игрок"
        names.append(name)
        steam = row.get("steam_id")
        steam_s = str(steam).strip() if steam is not None else ""
        if _STEAM_RE.fullmatch(steam_s) is None:
            reasons.append(f"Нет номера Steam: {name}.")
            continue
        if steam_s not in allowlist:
            reasons.append(f"Нет в составе: {name}.")
            continue
        person = {
            "name": name[:32],
            "player_id": None,
            "steam_id": steam_s,
        }
        slot = ready_ct if row.get("side") == "team_a" else ready_t
        if slot is not None:
            crowded = True
            continue
        if row.get("side") == "team_a":
            ready_ct = person
        else:
            ready_t = person
    if crowded or len(on_side) != 2 or ready_ct is None or ready_t is None:
        shown = ", ".join(names) if names else "никого"
        reasons.append(f"На сторонах должны быть двое. Сейчас: {shown}.")
    if reasons:
        return DuelStartCheck(False, tuple(dict.fromkeys(reasons)))
    assert ready_ct is not None and ready_t is not None
    pair = {"a": ready_ct, "b": ready_t}
    if named_steams is not None and {ready_ct["steam_id"], ready_t["steam_id"]} != named_steams:
        return DuelStartCheck(False, ("На сторонах должна быть названная пара.",))
    if series.get("rounds") and not _same_pair(series, pair):
        return DuelStartCheck(False, ("Сначала перезапуск.",))
    if series.get("counting") and _same_pair(series, pair):
        return DuelStartCheck(True, (), pair, unchanged=True)
    return DuelStartCheck(True, (), pair, unchanged=False)


def arm_duel(
    series: dict[str, Any],
    *,
    allowlist: set[str],
    players: list[Any],
    seen_at: datetime | None,
    now: datetime,
    action_id: str,
    named_steams: set[str] | None = None,
) -> SeriesResult:
    current, token, replay = _begin(series, action_id)
    if replay:
        return replay
    check = check_duel_start(
        current,
        allowlist=allowlist,
        players=players,
        seen_at=seen_at,
        now=now,
        named_steams=named_steams,
    )
    if not check.ready or check.pair is None:
        raise SeriesError("start_refused", list(check.reasons))
    if check.unchanged:
        return SeriesResult(series=current, duplicate=True)
    current["players"] = check.pair
    current["counting"] = True
    current["pending"] = None
    if current["phase"] == "deathmatch":
        current["phase"] = "duel"
    return _commit(current, token)


def declare_rounds(
    series: dict[str, Any],
    *,
    marks: list[str],
    action_id: str,
    seen_seq: int | None = None,
) -> SeriesResult:
    """Replace this duel's round list. Score and bans are derived from it.

    Left (a) is CT for the whole duel, right (b) is T. A mark past a closed
    window that is not already banned is refused.
    """
    current, token, replay = _begin(series, action_id)
    if replay:
        return replay
    if current["phase"] == "map":
        raise SeriesError("map_started")
    if current["phase"] not in {"duel", "deathmatch"}:
        raise SeriesError("phase")
    _require_slot(current)
    if not isinstance(marks, list) or len(marks) > 7:
        raise SeriesError("rounds_full")

    rounds: list[dict[str, Any]] = []
    for raw in marks:
        side = raw.strip().lower() if isinstance(raw, str) else ""
        if side not in {"ct", "t"}:
            raise SeriesError("history")
        rounds.append(
            {
                "n": len(rounds) + 1,
                "winner": "a" if side == "ct" else "b",
                "side": side,
            }
        )

    new_n = len(rounds)
    duel = int(current["duel"])
    for end, _count in _windows_of(current)[duel]:
        if end >= new_n:
            continue
        winner = _prefix_winner(current, rounds, duel, end)
        ban = _ban_at(current, end)
        previous = (
            _prefix_winner(current, current["rounds"], duel, end)
            if len(current["rounds"]) >= end
            else None
        )
        if ban is None or ban.get("by") != winner or previous != winner:
            raise SeriesError("bans_due")

    dropped: list[str] = []
    kept: list[dict[str, Any]] = []
    for ban in current["bans"]:
        if not isinstance(ban, dict) or ban.get("duel") != duel:
            kept.append(ban)
            continue
        end = ban.get("end")
        if not isinstance(end, int) or end > new_n:
            dropped.extend(_ban_maps(ban))
            continue
        if ban.get("by") != _prefix_winner(current, rounds, duel, end):
            dropped.extend(_ban_maps(ban))
            continue
        kept.append(ban)
    current["bans"] = kept
    current["rounds"] = rounds
    if rounds and current["phase"] == "deathmatch":
        current["phase"] = "duel"
    _unban(current, dropped)
    _open_choice(current)
    current["pending"] = None
    current["notice"] = None
    if isinstance(seen_seq, int) and seen_seq >= 1:
        current["count_after_seq"] = seen_seq
    return _commit(current, token)


def ban_maps(
    series: dict[str, Any],
    *,
    by: str,
    maps: list[str],
    action_id: str,
) -> SeriesResult:
    current, token, replay = _begin(series, action_id)
    if replay:
        return replay
    if current["phase"] != "duel":
        raise SeriesError("phase")
    _require_slot(current)
    if by not in {"a", "b"}:
        raise SeriesError("banner")
    due = window_due(current)
    if due is None:
        raise SeriesError("bans_not_due")
    if by != due["by"]:
        raise SeriesError("banner")
    tokens: list[str] = []
    for raw in maps:
        token = _map_token(raw)
        if token in tokens:
            raise SeriesError("map_duplicate")
        tokens.append(token)
    if len(tokens) != due["count"]:
        raise SeriesError("ban_count")
    pool = [row for row in current["maps"] if row["state"] == "pool"]
    if len(tokens) >= len(pool):
        raise SeriesError("map_count")
    by_name = {row["name"]: row for row in current["maps"]}
    for token in tokens:
        row = by_name.get(token)
        if row is None or row["state"] != "pool":
            raise SeriesError("map_not_in_pool")
        row["state"] = "banned"
    current["bans"].append(
        {"duel": current["duel"], "end": due["end"], "by": by, "maps": tokens}
    )
    _promote_last(current)
    current["notice"] = None
    return _commit(current, token)


def void_last_round(series: dict[str, Any], *, action_id: str) -> SeriesResult:
    current, token, replay = _begin(series, action_id)
    if replay:
        return replay
    if current["phase"] != "duel":
        raise SeriesError("phase")
    if not current["rounds"]:
        raise SeriesError("rounds")
    current["rounds"].pop()
    dropped: list[str] = []
    kept: list[dict[str, Any]] = []
    n = len(current["rounds"])
    for ban in current["bans"]:
        if ban["duel"] == current["duel"] and ban["end"] > n:
            dropped.extend(ban["maps"])
        else:
            kept.append(ban)
    current["bans"] = kept
    _unban(current, dropped)
    _open_choice(current)
    current["notice"] = {"text": "раунд не засчитан", "ttl_ms": _NOTICE_MS}
    return _commit(current, token)


def reset_duel(series: dict[str, Any], *, action_id: str) -> SeriesResult:
    current, token, replay = _begin(series, action_id)
    if replay:
        return replay
    if current["phase"] == "map":
        raise SeriesError("map_started")
    if current["phase"] not in {"duel", "deathmatch"}:
        raise SeriesError("phase")
    dropped: list[str] = []
    kept: list[dict[str, Any]] = []
    for ban in current["bans"]:
        if ban["duel"] == current["duel"]:
            dropped.extend(ban["maps"])
        else:
            kept.append(ban)
    current["bans"] = kept
    _unban(current, dropped)
    for row in current["maps"]:
        if row["state"] == "chosen":
            row["state"] = "pool"
    current["rounds"] = []
    current["players"] = {"a": None, "b": None}
    current["side"] = None
    current["side_team"] = None
    current["ot"] = "none"
    current["phase"] = "duel"
    current["pending"] = None
    current["counting"] = False
    current["notice"] = {"text": "дуэль начинается заново", "ttl_ms": _NOTICE_MS}
    return _commit(current, token)


def set_side(series: dict[str, Any], *, side: str, action_id: str) -> SeriesResult:
    current, token, replay = _begin(series, action_id)
    if replay:
        return replay
    _ready_for_side(current)
    if side not in {"ct", "t"}:
        raise SeriesError("side")
    current["side"] = side
    current["side_team"] = _majority(current["rounds"])
    current["notice"] = None
    return _commit(current, token)


def start_map(series: dict[str, Any], *, action_id: str) -> SeriesResult:
    current, token, replay = _begin(series, action_id)
    if replay:
        return replay
    _ready_for_side(current)
    if current["side"] not in {"ct", "t"} or current["side_team"] != _majority(current["rounds"]):
        raise SeriesError("side")
    for row in current["maps"]:
        if row["state"] in {"pool", "chosen"}:
            row["state"] = "chosen"
            break
    current["phase"] = "map"
    current["counting"] = False
    current["ot"] = "none"
    current["notice"] = None
    current["pending"] = None
    return _commit(current, token, zero_map_score=True)


def finish_map(series: dict[str, Any], *, action_id: str) -> SeriesResult:
    current, token, replay = _begin(series, action_id)
    if replay:
        return replay
    if current["phase"] != "map":
        raise SeriesError("phase")
    chosen = [row for row in current["maps"] if row["state"] == "chosen"]
    if len(chosen) != 1:
        raise SeriesError("map_count")
    chosen[0]["state"] = "played"
    for row in current["maps"]:
        if row["state"] == "banned":
            row["state"] = "pool"
    current["rounds"] = []
    current["players"] = {"a": None, "b": None}
    current["side"] = None
    current["side_team"] = None
    current["ot"] = "none"
    current["notice"] = None
    current["pending"] = None
    current["counting"] = False
    if current["duel"] >= 3:
        current["phase"] = "interview"
        current["slot"] = current["duel"]
    else:
        current["phase"] = "duel"
        current["slot"] = None
    return _commit(current, token)


def assign_duel(series: dict[str, Any], *, duel: int, action_id: str) -> SeriesResult:
    """Pick where the next rounds are written. Does not erase another duel's bans."""
    current, token, replay = _begin(series, action_id)
    if replay:
        return replay
    if duel not in {1, 2, 3}:
        raise SeriesError("duel")
    if current["phase"] == "map":
        raise SeriesError("map_started", ["Этот номер закрыт. Карта уже началась."])
    if current["phase"] in {"interview", "done"}:
        raise SeriesError("phase")
    played = sum(
        1
        for row in current["maps"]
        if isinstance(row, dict) and row.get("state") == "played"
    )
    if played != duel - 1:
        nxt = played + 1
        raise SeriesError("duel_order", [f"Сейчас можно открыть только дуэль {nxt}."])
    if current["rounds"] and int(current["duel"]) != duel:
        raise SeriesError("rounds", ["Сначала закончите эту дуэль."])
    current["duel"] = duel
    current["slot"] = duel
    return _commit(current, token)


def ready_to_start_map(series: dict[str, Any]) -> None:
    """Same checks as starting the map, without writing."""
    if not isinstance(series, dict):
        raise SeriesError("series")
    _ready_for_side(series)
    if series["side"] not in {"ct", "t"} or series["side_team"] != _majority(series["rounds"]):
        raise SeriesError("side")


def set_ot(series: dict[str, Any], *, mark: str, action_id: str) -> SeriesResult:
    current, token, replay = _begin(series, action_id)
    if replay:
        return replay
    if current["phase"] != "map":
        raise SeriesError("phase")
    if mark not in _OT:
        raise SeriesError("ot")
    if _OT.index(mark) < _OT.index(str(current["ot"])):
        raise SeriesError("ot")
    current["ot"] = mark
    return _commit(current, token)


def _ready_for_side(current: dict[str, Any]) -> None:
    if current["phase"] != "duel":
        raise SeriesError("phase")
    if len(current["rounds"]) != 7:
        raise SeriesError("rounds")
    if window_due(current) is not None:
        raise SeriesError("bans_due")
    live = [row for row in current["maps"] if row["state"] in {"pool", "chosen"}]
    if len(live) != 1:
        raise SeriesError("map_count")


def _promote_last(current: dict[str, Any]) -> None:
    if any(row["state"] == "chosen" for row in current["maps"]):
        return
    pool = [row for row in current["maps"] if row["state"] == "pool"]
    if len(pool) == 1:
        pool[0]["state"] = "chosen"


def _unban(current: dict[str, Any], names: list[str]) -> None:
    wanted = set(names)
    for row in current["maps"]:
        if row["name"] in wanted and row["state"] == "banned":
            row["state"] = "pool"


def _open_choice(current: dict[str, Any]) -> None:
    live = [row for row in current["maps"] if row["state"] in {"pool", "chosen"}]
    if len(live) != 1:
        for row in current["maps"]:
            if row["state"] == "chosen":
                row["state"] = "pool"
        current["side"] = None
        current["side_team"] = None
        return
    if len(current["rounds"]) < 7:
        current["side"] = None
        current["side_team"] = None


def _window_winner(series: dict[str, Any], end: int) -> str:
    start, stop = _bounds(series, int(series["duel"]), end)
    chunk = [
        row
        for row in series["rounds"]
        if isinstance(row, dict) and isinstance(row.get("n"), int) and start <= row["n"] <= stop
    ]
    if len(chunk) != stop - start + 1:
        raise SeriesError("window_open")
    return _majority(chunk)


def _bounds(series: dict[str, Any], duel: int, end: int) -> tuple[int, int]:
    ends = [item[0] for item in _windows_of(series)[duel]]
    if end not in ends:
        raise SeriesError("window")
    index = ends.index(end)
    start = 1 if index == 0 else ends[index - 1] + 1
    return start, end


def _marks(series: dict[str, Any]) -> list[str]:
    """CT/T ribbon. Empty when an older round has no side, so the tape cannot lie."""
    rounds = series.get("rounds")
    if not isinstance(rounds, list) or not rounds:
        return []
    marks: list[str] = []
    for row in rounds:
        side = row.get("side") if isinstance(row, dict) else None
        if side not in {"ct", "t"}:
            return []
        marks.append(side)
    return marks


def _prefix_winner(
    series: dict[str, Any], rounds: list[dict[str, Any]], duel: int, end: int
) -> str:
    start, stop = _bounds(series, duel, end)
    chunk = [
        row
        for row in rounds
        if isinstance(row, dict) and isinstance(row.get("n"), int) and start <= row["n"] <= stop
    ]
    if len(chunk) != stop - start + 1:
        raise SeriesError("window_open")
    return _majority(chunk)


def _ban_at(series: dict[str, Any], end: int) -> dict[str, Any] | None:
    for ban in series["bans"]:
        if isinstance(ban, dict) and ban.get("duel") == series.get("duel") and ban.get("end") == end:
            return ban
    return None


def _ban_maps(ban: dict[str, Any]) -> list[str]:
    names = ban.get("maps")
    if not isinstance(names, list):
        return []
    return [name for name in names if isinstance(name, str)]


def _slot_is_open(series: dict[str, Any]) -> bool:
    if "slot" not in series:
        return True
    return series.get("slot") == series.get("duel")


def _require_slot(current: dict[str, Any]) -> None:
    if not _slot_is_open(current):
        raise SeriesError("duel_slot", ["Сначала выберите номер дуэли."])


def _snapshot_fresh(seen_at: datetime | None, now: datetime) -> bool:
    if seen_at is None:
        return False
    if seen_at.tzinfo is None:
        seen_at = seen_at.replace(tzinfo=UTC)
    if now.tzinfo is None:
        now = now.replace(tzinfo=UTC)
    age = now - seen_at
    return timedelta(seconds=-5) <= age <= _SNAPSHOT_MAX_AGE


def _same_pair(series: dict[str, Any], pair: dict[str, dict[str, Any]]) -> bool:
    players = series.get("players") if isinstance(series.get("players"), dict) else {}
    for key in ("a", "b"):
        current = players.get(key) if isinstance(players, dict) else None
        steam = current.get("steam_id") if isinstance(current, dict) else None
        if steam != pair[key]["steam_id"]:
            return False
    return True


def _pair_steam(series: dict[str, Any], key: str) -> str | None:
    players = series.get("players") if isinstance(series.get("players"), dict) else {}
    person = players.get(key) if isinstance(players, dict) else None
    steam = person.get("steam_id") if isinstance(person, dict) else None
    steam_s = str(steam).strip() if steam is not None else ""
    if _STEAM_RE.fullmatch(steam_s) is None:
        return None
    return steam_s


def _steam(raw: object) -> str | None:
    if raw is None or raw == "":
        return None
    if not isinstance(raw, str) or _STEAM_RE.fullmatch(raw) is None:
        raise SeriesError("player")
    return raw


def _majority(rounds: list[dict[str, Any]]) -> str:
    a, b = duel_score({"rounds": rounds})
    if a == b:
        raise SeriesError("tie")
    return "a" if a > b else "b"


def _public_person(raw: object) -> dict[str, str] | None:
    if not isinstance(raw, dict):
        return None
    name = raw.get("name")
    if not isinstance(name, str) or not name.strip():
        return None
    return {"name": name.strip()}


def map_load_target(series: dict[str, Any], name: str) -> tuple[str, str | None]:
    """Label plus workshop number for one series map. Any state is allowed."""
    if not isinstance(series, dict):
        raise SeriesError("series")
    token = _map_token(name)
    for row in series.get("maps") or []:
        if not isinstance(row, dict) or row.get("name") != token:
            continue
        raw = row.get("workshop_id")
        if raw is None or raw == "":
            return token, None
        if not isinstance(raw, str):
            raise SeriesError("workshop")
        return token, _workshop_id(raw)
    raise SeriesError("map_name")


def _map_line(raw: object) -> tuple[str, str | None]:
    if not isinstance(raw, str):
        raise SeriesError("map_name")
    parts = raw.strip().lower().split()
    if len(parts) == 1:
        return _map_token(parts[0]), None
    if len(parts) == 2 and parts[1].isdigit():
        return _map_token(parts[0]), _workshop_id(parts[1])
    raise SeriesError("map_name")


def _workshop_id(raw: str) -> str:
    if _WORKSHOP_RE.fullmatch(raw) is None:
        raise SeriesError("workshop")
    return raw


def _map_token(raw: object) -> str:
    if not isinstance(raw, str):
        raise SeriesError("map_name")
    token = raw.strip().lower()
    if _MAP_RE.fullmatch(token) is None:
        raise SeriesError("map_name")
    return token


def _person(raw: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise SeriesError("player")
    name = raw.get("name")
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 32:
        raise SeriesError("player")
    player_id = raw.get("player_id")
    if player_id is not None:
        if not isinstance(player_id, str) or not player_id.strip() or len(player_id) > 36:
            raise SeriesError("player")
        player_id = player_id.strip()
    return {
        "player_id": player_id,
        "name": name.strip(),
        "steam_id": _steam(raw.get("steam_id")),
    }


def _begin(
    series: dict[str, Any], action_id: str
) -> tuple[dict[str, Any], str, SeriesResult | None]:
    current = _require(series)
    token = _action(action_id)
    if token in current["seen"]:
        return current, token, SeriesResult(series=current, duplicate=True)
    return current, token, None


def _commit(current: dict[str, Any], token: str, *, zero_map_score: bool = False) -> SeriesResult:
    seen = [item for item in current["seen"] if isinstance(item, str)]
    seen.append(token)
    current["seen"] = seen[-32:]
    current["version"] = int(current["version"]) + 1
    return SeriesResult(series=current, zero_map_score=zero_map_score)


def _action(action_id: object) -> str:
    if not isinstance(action_id, str):
        raise SeriesError("action_id")
    token = action_id.strip()
    if not token or len(token) > 64:
        raise SeriesError("action_id")
    return token


def _require(series: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(series, dict):
        raise SeriesError("series")
    current = copy.deepcopy(series)
    for key in _REQUIRED:
        if key not in current:
            raise SeriesError("series")
    if current["phase"] not in _PHASES or current["duel"] not in {1, 2, 3}:
        raise SeriesError("series")
    if not isinstance(current["version"], int) or current["version"] < 1:
        raise SeriesError("series")
    if not isinstance(current["maps"], list) or not isinstance(current["rounds"], list):
        raise SeriesError("series")
    if not isinstance(current["bans"], list) or not isinstance(current["seen"], list):
        raise SeriesError("series")
    return current
