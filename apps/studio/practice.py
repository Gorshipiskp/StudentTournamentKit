"""Practice is a separate, capability-scoped transport. Never command a tournament bridge."""

import re
import time
from threading import Lock

from . import camera, rules
from .rules import current, need, request, uid

RIG_ROLES = ("server", "archive", "camera")
TITLES = {
    "server": "Сервер CS2",
    "agent": "OBS",
    "overlay": "Табло",
    "director": "Режиссёр",
    "judge": "Судья",
    "operator": "Оператор",
    "camera": "Камера",
    "watch": "Комментатор",
    "archive": "Архив",
}
COMMANDS = {
    "pause": "PauseMatch",
    "resume": "ResumeMatch",
    "record": "StartDemo",
    "stop_record": "StopDemo",
}


def new():
    t = rules.create("Генеральная репетиция", 2, 5, live=True)
    t["practice"] = True
    for i, label in enumerate(("NORTH", "FLARE")):
        t["teams"][i] = rules.team(
            label, [{"nick": f"Бот {j + 1}"} for j in range(5)], 5, False
        )
    rules.seed(t)
    current(t).update(map="dust2", side=None, auto_demo=True)
    return t


def roster(t, m, rows):
    # A bot has no reliable SteamID. Lock sides to the first full roster, including after halftime.
    sides = {"team_a": [], "team_b": []}
    m.update(roster={}, side=None, admitted=False)
    for row in rows:
        side = row.get("side")
        if row.get("is_bot") is not True or side not in sides or not row.get("name"):
            return
        sides[side].append(row)
    if any(len(side) != 5 for side in sides.values()):
        return
    names = {p["name"] for p in rows}
    if len(names) != 10:
        return
    if not m.get("bots"):
        m["bots"] = [[r["name"] for r in players] for players in sides.values()]
    for idx, members in enumerate(m["bots"]):
        if set(members) == {r["name"] for r in sides["team_a"]} and names == {
            n for group in m["bots"] for n in group
        }:
            m["side"] = idx
    if m["side"] is None:
        return
    by_name = {r["name"]: r for r in rows}
    for team, members in enumerate(m["bots"]):
        for slot, name in enumerate(members):
            row = by_name[name]
            key = f"bot-{team}-{slot}"
            t["teams"][team]["players"][slot].update(nick=name[:20], steam=key)
            m["roster"][key] = (
                {k: row.get(k) for k in ("weapon", "hp", "alive", "money", "slot")}
                if row.get("details")
                else {}
            )
    m["admitted"] = True


def auto_record(t, m):
    if (
        m.get("auto_demo")
        and m["status"] == "ready"
        and (t["format"] != "show" or m["bans"])
        and not m.get("stopped_at")
        and not m.get("record_id")
        and not m["pending"]
        and not m["error"]
        and not m.get("closing")
        and not m["demo"]
        and not rules.ready(t, m)
    ):
        request(t, m, "record")
        return "Запрошена автоматическая запись GOTV"
    return ""


def action(t, m, kind, data):
    if kind in ("mark", "focus", "replay"):
        need(not m.get("closing") and m["status"] != "done", "Карта завершена.")
    if kind == "mark":
        need(m["status"] == "playing", "Дождитесь начала игры.")
        obs = t.get("obs", {})
        now = time.time()
        at = (
            (obs["duration"] / 1000 + now - obs["at"])
            if obs.get("record")
            and now - obs.get("at", 0) < 5
            and type(obs.get("duration")) is int
            else None
        )
        m.setdefault("marks", []).append(
            {"at": now, "score": m["score"][:], "label": "Момент", "obs_seconds": at}
        )
        m["marks"] = m["marks"][-200:]
        t["save_clip"] = uid()
        t["save_at"] = now
        return "Момент отмечен"
    if kind == "replay":
        obs = t.get("obs", {})
        need(
            m["status"] == "playing"
            and obs.get("saved")
            and not obs.get("replaying")
            and time.time() - obs.get("at", 0) < 6
            and obs.get("saved") == t.get("save_clip")
            and t["scene"] == "game",
            "Сначала сохраните момент через OBS.",
        )
        t["replay"] = {"id": uid(), "at": time.time(), "clip": obs["saved"]}
        return "Запрошен повтор"
    if kind == "focus":
        target = data.get("target")
        if target == "bomb":
            target = next(
                (
                    p.get("slot")
                    for p in m["roster"].values()
                    if p.get("weapon") == "c4" and p.get("alive")
                ),
                None,
            )
            need(target is not None, "Сейчас ни у кого нет бомбы в руках.")
        identity = "" if target == "auto" else subject(m, target)
        need(
            target == "auto" or identity,
            "Игрок недоступен. Проверьте состав и здоровье.",
        )
        cue = uid()
        t["focus"] = {
            "id": cue,
            "target": target,
            "at": time.time(),
            "match": m["id"],
            "expected": camera.identity(cue, identity) if identity else "",
        }
        return "Выбрана автоматическая камера" if target == "auto" else "Выбран игрок"
    if kind == "auto_demo":
        need(
            t["live"]
            and m["status"] == "ready"
            and not m["pending"]
            and not m["recording"],
            "Запись уже запрошена.",
        )
        need(
            m.get("auto_demo") or not (m.get("stopped_at") or m["demo"]),
            "Для этой карты уже есть запись.",
        )
        m["auto_demo"] = not m.get("auto_demo")
        return "Автозапись включена" if m["auto_demo"] else "Автозапись выключена"
    if kind == "close_map":
        need(
            t["live"]
            and m["status"] == "playing"
            and not m["pending"]
            and m["recording"],
            "Нет активной записи.",
        )
        need(
            m["review"] == "none"
            and not m["paused"]
            and not m["gap"]
            and m["score"][0] != m["score"][1],
            "Завершите проверку и сверьте счёт.",
        )
        m["closing"] = True
        request(t, m, "stop_record")
        return "Завершение карты · сохраняем демо"
    if kind == "shutdown":
        need(
            t.get("practice") and not m["pending"] and not m["recording"],
            "Сначала завершите запись.",
        )
        need(not m.get("closing") or m["demo"], "Сначала дождитесь сохранения демо.")
        t["shutdown"] = True
        return "Запрошена остановка тестового сервера"
    return None


def accepted(t, m):
    kind = m["pending"]["kind"]
    if kind == "record":
        m.update(record_id=m["pending"]["id"], record_at=time.time())
    elif kind == "stop_record":
        m.update(stopped_at=time.time())
    rules.confirmed(t, m)


def practice_report(t, d):
    from .bridge import ingest

    m = current(t)
    need(t.get("practice") and m["id"] == d.get("match"), "Другая репетиция.")
    if d.get("exit") is not None:
        need(type(d["exit"]) is int, "Нет кода завершения.")
        t["server_exit"] = d["exit"]
        return "Сервер остановлен" if not d["exit"] else "Сервер завершился с ошибкой"
    if t.get("shutdown"):
        return False
    if d.get("issue"):
        t["rig_error"] = "Не удалось прочитать демо. Проверьте GOTV и файл на сервере."
    logs = []
    p = m["pending"]
    ack = d.get("ack")
    if p and ack and ack["id"] == p["id"] and not p["sent"]:
        if ack.get("ok") is not True:
            m.update(
                error="Сервер не подтвердил команду. Проверьте консоль.",
                pending=None,
                closing=False,
            )
            logs.append(m["error"])
        elif p["kind"] in ("record", "stop_record"):
            accepted(t, m)
            logs.append("Команда GOTV принята")
        else:
            p["sent"] = True
    for e in d.get("events", []):
        need(
            e["type"]
            in (
                "heartbeat",
                "round_start",
                "round_end",
                "round_mvp",
                "bomb_planted",
                "bomb_defused",
                "bomb_exploded",
                "match_completed",
            ),
            "Неизвестное событие.",
        )
        e["match_id"] = m["id"]
        result = ingest(t, e)
        if result:
            logs.append(result)
    if m["pending"] and time.time() - m["pending"]["at"] > 35:
        m.update(
            pending=None, error="Истекло время ожидания. Сверьте сервер.", closing=False
        )
        logs.append(m["error"])
    return " · ".join(logs)


def plan(t):
    m = current(t)
    p = m["pending"]
    cmd = None
    if p and not p["sent"] and p["kind"] in COMMANDS:
        cmd = {"id": p["id"], "type": COMMANDS[p["kind"]]}
    return {
        "match": m["id"],
        "command": cmd,
        "busy": bool(m["seq"] or "server_exit" in t),
        "playing": m["status"] == "playing",
        "stop": bool(t.get("shutdown")),
        "upload": m.get("record_id") if m.get("stopped_at") and not m["demo"] else None,
    }


def subject(m, target):
    if type(target) is not int or not 0 <= target < 64 or time.time() - m["last"] > 15:
        return None
    ids = [
        sid
        for sid, player in m["roster"].items()
        if player.get("slot") == target and player.get("alive") is True
    ]
    if len(ids) != 1:
        return None
    if m.get("bots"):
        return next(
            (
                name
                for team, roster in enumerate(m["bots"])
                for i, name in enumerate(roster)
                if f"bot-{team}-{i}" == ids[0]
            ),
            None,
        )
    return ids[0]


def camera_plan(t, last):
    m = current(t)
    f = t.get("focus")
    if (
        not f
        or f.get("match") != m["id"]
        or f["id"] == last
        or m.get("closing")
        or m["status"] == "done"
        or t.get("shutdown")
    ):
        return None
    age = time.time() - f["at"]
    if not 0 <= age < camera.MAX_AGE:
        return None
    if f["target"] != "auto":
        now = subject(m, f["target"])
        if not now or camera.identity(f["id"], now) != f["expected"]:
            return None
    return {**f, "bot": bool(m.get("bots")), "ttl": camera.MAX_AGE - age}


class Stations:
    """Ephemeral status only. Do not persist IP addresses, invitations or a computer fingerprint."""

    def __init__(self):
        self.lock = Lock()
        self.seen = {}
        self.lease = {}
        self.cameras = {}

    def camera(self, mid, session=None, data=None):
        stamp = time.monotonic()
        with self.lock:
            self.cameras = {k: v for k, v in self.cameras.items() if stamp - v[0] < 4}
            old = self.cameras.get(mid)
            if data is None:
                return old[2] if old else None
            need(
                isinstance(session, str) and re.fullmatch(r"[a-f0-9]{16}", session),
                "Нет номера запуска.",
            )
            need(not old or old[1] == session, "Камера уже подключена к этому матчу.")
            need(isinstance(data, dict), "Проверьте статус камеры.")
            cue = data.get("cue", "")
            status = data.get("result", "")
            need(
                isinstance(cue, str)
                and (
                    (not cue and status == "")
                    or (re.fullmatch(r"[a-f0-9]{16}", cue) and status in camera.RESULTS)
                ),
                "Проверьте номер команды.",
            )
            info = {
                "automatic": data.get("automatic") is True,
                "telemetry": data.get("telemetry") is True,
                "cue": cue,
                "result": status,
            }
            self.cameras[mid] = stamp, session, info
            return info

    def report(self, mid, role, host, session=None):
        now = time.monotonic()
        with self.lock:
            self.seen = {k: v for k, v in self.seen.items() if now - v < 12}
            self.lease = {k: v for k, v in self.lease.items() if now - v[0] < 15}
            if session:
                need(re.fullmatch(r"[a-f0-9]{16}", session), "Нет номера запуска.")
                old = self.lease.get(mid)
                need(not old or old[1] == session, "К этой карте уже подключён сервер.")
                self.lease[mid] = (now, session)
            if role in TITLES:
                self.seen[(mid, role, host)] = now
            online = [(r, h) for (key, r, h) in self.seen if key == mid]
            return {
                "roles": {r: TITLES[r] for r, h in online},
                "addresses": len({h for r, h in online}),
            }
