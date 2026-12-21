"""Signed Bridge transport and projection from CS2 sides to tournament teams."""

import hashlib
import hmac
import json
import logging
import math
import os
import time
from datetime import UTC, datetime

import httpx

from . import practice
from .rules import admit_ids, confirmed, current, need, request


def signature(secret, body):
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def players(t, m, rows):
    if t.get("practice"):
        return practice.roster(t, m, rows)
    known = {
        p["steam"]: i
        for i, n in enumerate(m["teams"])
        for p in t["teams"][n]["players"]
    }
    roster = {}
    sides = [set(), set()]
    mismatch = False
    for p in rows:
        sid = str(p.get("steam_id", ""))
        if (
            p.get("is_bot") is True
            or sid not in known
            or sid in roster
            or p.get("side") not in ("team_a", "team_b")
        ):
            mismatch = True
            continue
        sides[known[sid]].add(p["side"])
        roster[sid] = (
            {}
            if p.get("details") is False
            else {k: p.get(k) for k in ("weapon", "money", "hp", "alive", "slot")}
        )
    m["roster"] = roster
    m["side"] = None
    if not mismatch and len(sides[0]) == len(sides[1]) == 1 and sides[0] != sides[1]:
        m["side"] = int("team_a" in sides[1])


def event_time(e, now):
    stamp = datetime.fromisoformat(e["timestamp"])
    need(
        stamp.tzinfo is not None and abs(now - stamp.timestamp()) <= 60,
        "Проверьте синхронизацию часов Studio и Bridge.",
    )
    return min(now, stamp.timestamp())


def update_bomb(m, bomb, stamp):
    if not isinstance(bomb, dict):
        return
    if bomb.get("active") is False:
        if m["fx"].get("type") == "bomb":
            m["fx"] = {}
        return
    left = bomb.get("seconds")
    duration = bomb.get("duration")
    if bomb.get("active") is not True or not all(
        type(v) in (float, int) and math.isfinite(v) and 0 < v <= 120
        for v in (left, duration)
    ):
        return
    site = bomb.get("site")
    m["fx"] = {
        "type": "bomb",
        "end": stamp + left,
        "site": site if site in ("A", "B") else "•",
        "duration": max(duration, left),
    }


def ingest(t, e):
    m = current(t)
    need(m and t["live"] and m["id"] == e["match_id"], "Сверьте ID матча.")
    seq = e["sequence"]
    need(type(seq) is int and seq > 0, "Неверный номер события.")
    if seq <= m["seq"] or m["status"] == "done":
        return False
    stamp = event_time(e, time.time())
    p = e["payload"]
    kind = e["type"]
    playing = m["status"] == "playing"
    gap = playing and m["seq"] and seq != m["seq"] + 1
    m["seq"] = seq
    log = ""
    if gap:
        m.update(gap=True, notice="Пропуск событий. Сверьте счёт с сервером.")
        log = m["notice"]
    if isinstance(p.get("players"), list):
        players(t, m, p["players"])
    if p.get("map"):
        m["server_map"] = str(p["map"]).removeprefix("de_")
    if kind == "heartbeat":
        if (
            p.get("map")
            and type(p.get("paused")) is bool
            and isinstance(p.get("players"), list)
        ):
            m["last"] = stamp
            m["plugin"] = str(p.get("bridge_version", ""))[:20]
            if playing:
                update_bomb(m, p.get("bomb"), stamp)
        if not t.get("practice") and isinstance(p.get("allowlist"), list):
            m["admitted"] = set(p["allowlist"]) == set(admit_ids(t, m))
        if p.get("phase") in ("freeze", "live", "warmup"):
            m["phase"] = "buy" if p["phase"] == "freeze" else p["phase"]
        if type(p.get("paused")) is bool:
            m["paused"] = p["paused"]
            pending = m["pending"]
            if (
                pending
                and pending["sent"]
                and (
                    pending["kind"] in ("pause", "resume", "forfeit")
                    and m["paused"] == (pending["kind"] != "resume")
                    or pending["kind"] == "admit"
                    and m["admitted"]
                    or pending["kind"] == "map"
                    and m["map"] == m["server_map"]
                )
            ):
                confirmed(t, m)
                log = "Сервер подтвердил решение"
            elif m["paused"] and m["review"] == "requested" and not pending:
                m.update(review="paused", error="")
                log = "Пауза подтверждена сервером"
            elif not m["paused"] and m["review"] == "paused" and not pending:
                m.update(
                    review="requested",
                    error="Игра возобновлена вне панели. Проверьте сервер.",
                )
                log = m["error"]
        return practice.auto_record(t, m) or log
    if m.get("closing"):
        return log
    if not playing or p.get("phase") == "warmup":
        return log
    if kind == "round_start":
        m.update(phase="buy", fx={})
        if m["review"] == "requested" and not m["pending"]:
            request(t, m, "pause")
            log = "Проверка · пауза отправлена"
    elif kind == "round_end":
        score = p.get("score") or {}
        points = [score.get("team_a"), score.get("team_b")]
        valid = all(type(x) is int and 0 <= x <= 99 for x in points)
        if m["side"] == 1:
            points.reverse()
        if valid:
            m["observed"] = points
        if not valid or m["side"] is None or m["server_map"] != m["map"] or m["paused"]:
            m.update(gap=True, notice="Проверьте стороны, карту и счёт.")
        elif not m["gap"] and points != m["score"]:
            delta = [a - b for a, b in zip(points, m["score"])]
            if sorted(delta) != [0, 1]:
                m.update(gap=True, notice="Счёт изменился неожиданно. Нужна сверка.")
            else:
                m["score"] = points
                log = f"Раунд · {points[0]}:{points[1]}"
        if m["gap"]:
            return m["notice"]
        m["fx"] = {}
        if isinstance(p.get("mvp"), dict):
            m["fx"] = {
                "type": "mvp",
                "end": time.time() + 6,
                "nick": str(p["mvp"].get("name", ""))[:20],
            }
    elif kind == "bomb_planted":
        m["phase"] = "live"
        site = {1: "A", 2: "B", "A": "A", "B": "B"}.get(p.get("site"), "•")
        m["fx"] = {"type": "bomb", "end": stamp + 40, "site": site, "duration": 40}
    elif kind in ("bomb_defused", "bomb_exploded"):
        m["fx"] = {}
    elif kind == "match_completed":
        m["notice"] = "Сверьте итог и утвердите победителя."
        log = m["notice"]
    return log


def deliver(db, t, url, secret):
    if t.get("practice"):
        return
    m = current(t)
    p = m["pending"]
    error = ""
    if not p["sent"] and time.time() - p["at"] < 25:
        kind = p["kind"]
        command = {
            "admit": "SetPlayerAllowlist",
            "pause": "PauseMatch",
            "forfeit": "PauseMatch",
            "resume": "ResumeMatch",
            "map": "LoadMatch",
            "record": "StartDemo",
            "stop_record": "StopDemo",
        }[kind]
        payload = (
            {"steam_ids": admit_ids(t, m)}
            if kind == "admit"
            else {"map": "de_" + m["map"]}
            if kind == "map"
            else {}
        )
        body = json.dumps(
            {
                "type": command,
                "command_id": p["id"],
                "match_id": m["id"],
                "server_id": os.getenv("STUDIO_SERVER_ID", "").strip(),
                "timestamp": datetime.now(UTC).isoformat(timespec="milliseconds"),
                "payload": payload,
            }
        ).encode()
        try:
            resp = httpx.post(
                url.rstrip("/") + "/v1/commands",
                content=body,
                headers={
                    "X-STK-Signature": signature(secret, body),
                    "Content-Type": "application/json",
                },
                timeout=3,
                trust_env=False,
            )
            ack = resp.raise_for_status().json()
            if ack.get("command_id") != p["id"] or ack.get("status") not in (
                "confirmed",
                "duplicate",
            ):
                error = "Сервер отклонил команду."
        except (httpx.HTTPError, ValueError, AttributeError):
            error = "Нет ответа. Сверьте сервер перед повтором."
    elif time.time() - p["at"] >= 25:
        error = "Состояние игры не подтверждено. Проверьте сервер."
    else:
        return

    def apply(t):
        m = current(t)
        if not m or not m["pending"] or m["pending"]["id"] != p["id"]:
            return False
        if error:
            m.update(error=error, pending=None, closing=False)
            return error
        if p["kind"] in ("record", "stop_record"):
            practice.accepted(t, m)
            return "Команда GOTV принята. Проверьте файл."
        m["pending"]["sent"] = True
        return "Ждём подтверждения состояния игры"

    db.change(t["id"], apply)


def worker(db, url, secret, stop):
    while not stop.wait(0.5):
        try:
            for t in db.waiting():
                m = current(t)
                if t["live"] and m and m["pending"]:
                    deliver(db, t, url, secret)
        except Exception:
            logging.getLogger(__name__).exception("Ошибка очереди CS2")
