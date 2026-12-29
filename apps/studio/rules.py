"""Pure tournament rules. No network calls, database handles or credentials."""

import re
import secrets
import time

MAPS = ["inferno", "dust2", "ancient", "mirage", "nuke", "anubis", "train", "overpass"]
ROLES = ["Капитан", "Снайпер", "Стрелок", "Стрелок", "Поддержка"]
SCENES = ["game", "waiting", "teams", "duel", "veto", "break", "winner"]
BANS = [[2, 3, 2], [2, 2, 2], [2, 2, 1]]
DEMO = [
    ("NORTH", "nix art1k karo pace mist"),
    ("FLARE", "zeta koda ray firefly ion"),
    ("PRISM", "foil aqua optic prism soul"),
    ("VECTOR", "rush sage kean dune sky"),
]


class Conflict(Exception):
    pass


def need(ok, message):
    if not ok:
        raise Conflict(message)


def clean(value, size=32):
    need(
        isinstance(value, str)
        and 0 < len(value.strip()) <= size
        and value.isprintable(),
        f"Введите от 1 до {size} символов.",
    )
    return value.strip()


def uid():
    return secrets.token_hex(8)


def team(name, rows, size, live):
    need(len(rows) == size, f"Нужно игроков в составе — {size}.")
    players = []
    for i, row in enumerate(rows):
        nick = clean(row["nick"], 20)
        steam = row.get("steam", "").strip()
        need(
            (not steam and not live) or re.fullmatch(r"7656119[0-9]{10}", steam),
            "Укажите SteamID64 из 17 цифр.",
        )
        players.append(
            {
                "nick": nick,
                "steam": steam,
                "role": clean(row.get("role") or ROLES[i], 22),
            }
        )
    need(
        len({p["nick"].casefold() for p in players}) == size,
        "Ники в команде должны различаться.",
    )
    return {"name": clean(name, 18), "players": players}


def new_match(a, b, stage, number):
    return {
        "id": uid(),
        "teams": [a, b],
        "stage": stage,
        "number": number,
        "scheduled": 0,
        "status": "ready",
        "score": [0, 0],
        "winner": None,
        "reason": "",
        "review": "none",
        "paused": False,
        "seq": 0,
        "gap": False,
        "side": 0,
        "map": "mirage",
        "server_map": "",
        "last": 0,
        "roster": {},
        "phase": "waiting",
        "admitted": False,
        "pending": None,
        "error": "",
        "notice": "",
        "demo": None,
        "recording": None,
        "bans": [],
        "duel": [],
        "pair": [0, 0],
        "cards": [],
        "maps": [],
        "fx": {},
        "clock": 0,
        "rounds": [],
        "baseline": 0,
        "observed": None,
    }


def create(name, count, size, live=False, format="bo1", demo=False):
    need(
        2 <= count <= 16 and size in (1, 2, 3, 4, 5),
        "Проверьте размер сетки и составов.",
    )
    need(format in ("bo1", "bo3", "bo5", "show"), "Выберите формат матча.")
    t = {
        "id": uid(),
        "name": clean(name, 42),
        "size": size,
        "live": live,
        "format": format,
        "teams": [None] * count,
        "matches": [],
        "current": 0,
        "champion": None,
        "rev": 0,
        "version": 0,
        "scene": "waiting",
        "delay": 0,
        "staff": [],
        "obs": {},
        "ready": {},
        "starts": 0,
        "created": int(time.time()),
        "effect": 0,
    }
    if demo:
        for i, (label, nicks) in enumerate(DEMO):
            t["teams"][i] = team(
                label, [{"nick": p} for p in nicks.split()], size, False
            )
        seed(t)
        m = current(t)
        m.update(status="playing", score=[10, 8], phase="round")
        t["scene"] = "game"
    return t


def current(t):
    return t["matches"][t["current"]] if t["matches"] else None


def seed(t):
    need(not t["matches"] and all(t["teams"]), "Сначала заполните все составы.")
    count = len(t["teams"])
    stage = 1 << ((count - 1).bit_length() - 1)
    # The first pairs play qualifiers. Unpaired seeds advance one round.
    qualifiers = count - stage
    for i in range(qualifiers):
        t["matches"].append(new_match(2 * i, 2 * i + 1, stage, i + 1))
    byes = [None] * qualifiers + list(range(2 * qualifiers, count))
    while stage > 1:
        stage //= 2
        for i in range(stage):
            t["matches"].append(new_match(byes[2 * i], byes[2 * i + 1], stage, i + 1))
        byes = [None] * stage


def admit_ids(t, m):
    return [p["steam"] for n in m["teams"] for p in t["teams"][n]["players"]] + t[
        "staff"
    ]


def ban_due(m):
    n = len(m["duel"])
    limits = BANS[len(m["maps"])]
    return n in (3, 6, 7) and len(m["bans"]) < sum(limits[: {3: 1, 6: 2, 7: 3}[n]])


def duel_winner(m):
    n = len(m["duel"])
    rounds = m["duel"][{3: 0, 6: 3, 7: 6}[n] :]
    return int(sum(rounds) > len(rounds) // 2)


def finish(t, m, winner, reason):
    need(winner in (0, 1), "Выберите победителя.")
    m.update(
        status="done", winner=winner, reason=reason, review="none", pending=None, fx={}
    )
    t["scene"] = "winner"
    victor = m["teams"][winner]
    if m["stage"] == 1:
        t["champion"] = victor
    else:
        dest = next(
            x
            for x in t["matches"]
            if x["stage"] == m["stage"] // 2 and x["number"] == (m["number"] + 1) // 2
        )
        dest["teams"][(m["number"] - 1) % 2] = victor


def reset_broadcast(t):
    t.update(scene="waiting", obs={}, ready={})
    for key in ("focus", "replay", "save_at", "save_clip"):
        t.pop(key, None)


def result(t, m):
    need(
        m["status"] == "playing"
        and m["review"] == "none"
        and not m["gap"]
        and not m["pending"],
        "Завершите проверку и сверьте счёт.",
    )
    a, b = m["score"]
    need(a != b, "При равном счёте победителя нет.")
    win = int(b > a)
    m["maps"].append(
        {
            "id": m["id"],
            "name": m["map"],
            "score": [a, b],
            "winner": win,
            "demo": m["demo"],
            "marks": m.get("marks", []),
            "record_at": m.get("record_at"),
            "started_at": m.get("started_at"),
        }
    )
    wins = sum(x["winner"] == win for x in m["maps"])
    if (
        t["format"] == "bo1"
        or (t["format"] == "show" and len(m["maps"]) == 3)
        or (t["format"] in ("bo3", "bo5") and wins == int(t["format"][-1]) // 2 + 1)
    ):
        finish(
            t,
            m,
            int(sum(x["winner"] for x in m["maps"]) > len(m["maps"]) / 2),
            "По картам" if len(m["maps"]) > 1 else "По счёту",
        )
    else:
        previous = m["maps"]
        nxt = new_match(*m["teams"], m["stage"], m["number"])
        nxt.update(
            maps=previous,
            auto_demo=m.get("auto_demo", False),
            scheduled=m["scheduled"],
            map=next(x for x in MAPS if x not in [r["name"] for r in previous]),
        )
        # Clear optional per-map state too, especially GOTV finalisation and marks.
        m.clear()
        m.update(nxt)
        reset_broadcast(t)


def request(t, m, kind, loser=None):
    need(not m["pending"], "Дождитесь ответа сервера.")
    m["error"] = ""
    m["pending"] = {
        "id": uid(),
        "kind": kind,
        "loser": loser,
        "at": time.time(),
        "sent": False,
    }
    if not t["live"]:
        confirmed(t, m)


def confirmed(t, m):
    p = m["pending"]
    kind = p["kind"]
    m.update(pending=None, error="")
    if kind == "record":
        m["recording"] = "studio_" + p["id"] + ".dem"
    elif kind == "stop_record":
        m["recording"] = None
    elif kind == "admit":
        m["admitted"] = True
    elif kind == "pause":
        m.update(paused=True, review="paused")
    elif kind == "resume":
        m.update(paused=False, review="none")
    elif kind == "forfeit":
        finish(t, m, 1 - p["loser"], "Техническое поражение")
    elif kind == "map":
        m["notice"] = ""


def ready(t, m):
    if not t["live"]:
        return []
    reasons = []
    if time.time() - m["last"] > 15:
        reasons.append("Нет свежего сигнала CS2")
    if not m["admitted"]:
        reasons.append("Подтвердите список допуска")
    if m["server_map"] != m["map"]:
        reasons.append("Сверьте карту сервера")
    if m["paused"]:
        reasons.append("Сервер на паузе")
    if m["pending"]:
        reasons.append("Сервер ещё выполняет команду")
    if m["gap"]:
        reasons.append("Сверьте счёт")
    if len(m["roster"]) != 2 * t["size"] or m["side"] is None:
        reasons.append(
            "Проверьте обе пятёрки и стороны"
            if t["size"] == 5
            else "Проверьте составы и стороны"
        )
    return reasons


def validate_design(raw):
    need(isinstance(raw, dict), "Выберите оформление.")
    palette = {}
    for key in ("left", "right", "accent"):
        color = raw.get(key)
        need(
            isinstance(color, str) and re.fullmatch(r"#[a-fA-F0-9]{6}", color),
            "Проверьте цвет.",
        )
        palette[key] = color.lower()
    for key in ("money", "weapons", "players", "bottom"):
        need(type(raw.get(key)) is bool, "Проверьте настройки табло.")
        palette[key] = raw[key]
    palette["caption"] = clean(raw["caption"], 32) if raw.get("caption") else ""
    return palette


def execute(t, action, d):
    m = current(t)
    if action == "design":
        t["design"] = validate_design(d.get("design"))
        return "Обновлено оформление эфира"
    if action == "team":
        need(not m, "После посева составы зафиксированы.")
        i = d["index"]
        need(type(i) is int and 0 <= i < len(t["teams"]), "Нет такого места.")
        t["teams"][i] = team(d["name"], d["players"], t["size"], t["live"])
        if d.get("badge"):
            t["teams"][i]["badge"] = d["badge"]
        groups = [x for x in t["teams"] if x]
        need(
            len({x["name"].casefold() for x in groups}) == len(groups),
            "Команда с таким названием уже есть.",
        )
        ids = [p["steam"] for x in groups for p in x["players"] if p["steam"]]
        need(len(ids) == len(set(ids)), "SteamID уже есть в заявке.")
        return "Состав сохранён"
    if action == "seed":
        seed(t)
        return "Сетка готова"
    need(m, "Сначала создайте сетку.")
    from . import practice

    if t.get("practice"):
        need(
            action not in ("admit", "load", "map", "duel", "forfeit"),
            "Команда недоступна на тренировочном сервере.",
        )
        if t.get("shutdown"):
            need(
                action in ("result", "score", "design", "scene", "check"),
                "Создайте новую репетицию.",
            )
    result_text = practice.action(t, m, action, d)
    if result_text is not None:
        return result_text
    if action == "schedule":
        index = d["index"]
        seconds = d["seconds"]
        need(
            type(index) is int
            and 0 <= index < len(t["matches"])
            and t["matches"][index]["status"] == "ready",
            "Выберите предстоящий матч.",
        )
        need(
            type(seconds) is int and 0 <= seconds < 4102444800, "Проверьте время матча."
        )
        t["matches"][index]["scheduled"] = seconds
        return f"Расписание матча № {index + 1} обновлено"
    if action == "scene":
        scene = d["scene"]
        need(scene in SCENES, "Неизвестная сцена.")
        need(scene != "winner" or m["winner"] is not None, "Сначала утвердите итог.")
        need(
            scene not in ("duel", "veto") or m["status"] == "duel",
            "Сначала начните дуэль.",
        )
        t.update(scene=scene, effect=time.time())
        return "Сцена отправлена"
    if action == "delay":
        need(
            type(d["seconds"]) is int and 0 <= d["seconds"] <= 120,
            "Допустимая задержка 0–120 с.",
        )
        t["delay"] = d["seconds"]
        return "Сдвиг графики сохранён"
    if action in ("record", "stop_record"):
        need(
            t["live"] and m["status"] in ("ready", "playing", "done"),
            "Доступно на игровом сервере.",
        )
        if action == "record":
            need(
                t["format"] != "show" or m["bans"],
                "Сначала завершите дуэль и выберите карту.",
            )
            need(
                not m.get("recording")
                and not m.get("demo")
                and not m.get("stopped_at")
                and m["status"] != "done"
                and m["map"] == m["server_map"]
                and time.time() - m["last"] <= 15,
                "Проверьте карту и запись.",
            )
        else:
            need(m.get("recording"), "Нет запроса на запись.")
        request(t, m, action)
        return (
            "Запись" if action == "record" else "Остановка записи"
        ) + " · запрос GOTV"
    if action in ("next", "result", "load", "map", "duel"):
        need(
            not m.get("recording") and not m["pending"],
            "Завершите запись и дождитесь сервера.",
        )
    if action == "next":
        need(
            m["status"] == "done" and t["champion"] is None,
            "Сначала утвердите победителя.",
        )
        t["current"] += 1
        reset_broadcast(t)
        return "Открыта следующая пара"
    if action == "check":
        need(
            d["check"] in ("audio", "video", "record", "delay"), "Неизвестная проверка."
        )
        t["ready"][d["check"]] = not t["ready"].get(d["check"])
        return "Проверка обновлена"
    need(m["status"] != "done", "Результат уже утверждён.")
    if action == "review":
        need(not m.get("closing"), "Идёт сохранение карты.")
        need(
            m["status"] == "playing" and m["review"] == "none",
            "Проверка уже запрошена или игра ещё не началась.",
        )
        m["review"] = "requested"
        if m["paused"]:
            m["review"] = "paused"
        return "Запрошена проверка"
    if action == "cancel":
        need(
            m["review"] == "requested" and not m["pending"] and not m["error"],
            "Проверьте состояние сервера.",
        )
        m["review"] = "none"
        return "Запрос отменён"
    if action in ("resume", "forfeit", "pause"):
        need(
            m["review"] == ("requested" if action == "pause" else "paused"),
            "Сначала дождитесь паузы.",
        )
        if action == "forfeit":
            need(d.get("loser") in (0, 1), "Укажите проигравших.")
        request(t, m, action, d.get("loser"))
        return (
            {"pause": "Пауза", "resume": "Продолжение", "forfeit": "Техпоражение"}[
                action
            ]
            + " · "
            + ("запрос" if t["live"] else "подтверждено")
        )
    if action == "score":
        need(
            m["status"] == "playing" and not m["pending"],
            "Дождитесь начала игры или ответа сервера.",
        )
        score = d["score"]
        need(
            len(score) == 2 and all(type(x) is int and 0 <= x <= 99 for x in score),
            "Введите счёт от 0 до 99.",
        )
        reason = clean(d["reason"], 120)
        if t["live"]:
            need(
                time.time() - m["last"] < 15 and m["server_map"] == m["map"],
                "Восстановите связь перед сверкой.",
            )
        before = m["score"]
        m.update(score=score, gap=False, notice="", fx={})
        if not t["live"]:
            m["side"] = int(sum(score) >= 12)
        return f"Сверка {before} → {score} · {reason}"
    need(not m["pending"], "Дождитесь ответа сервера.")
    if action in ("map", "admit", "load", "start", "duel"):
        need(m["status"] == "ready", "Матч уже идёт.")
    if action == "map":
        need(
            not m.get("stopped_at") and not m.get("demo"),
            "К этой карте уже привязана запись.",
        )
        need(
            d["map"] in MAPS and d["map"] not in [x["name"] for x in m["maps"]],
            "Нужна новая карта.",
        )
        need(not m["bans"], "Карта выбрана в дуэли.")
        m["map"] = d["map"]
        return "Карта выбрана"
    if action == "admit":
        ids = d.get("staff", [])
        need(
            len(ids) <= 12 and all(re.fullmatch(r"7656119[0-9]{10}", s) for s in ids),
            "Проверьте SteamID персонала.",
        )
        t["staff"] = list(dict.fromkeys(ids))
        m["admitted"] = False
        request(t, m, "admit")
        return "Список допуска отправлен"
    if action == "load":
        need(t["live"] and m["admitted"], "Подтвердите допуск.")
        request(t, m, "map")
        return "Запрошена загрузка карты"
    if action == "start":
        need(t["format"] != "show" or m["bans"], "Сначала проведите дуэль.")
        if m.get("auto_demo"):
            need(m["recording"], "Дождитесь команды записи GOTV.")
        reasons = ready(t, m)
        need(not reasons, " · ".join(reasons))
        m.update(
            status="playing", phase="buy", notice="", fx={}, started_at=time.time()
        )
        t["scene"] = "game"
        return "Игра началась"
    if action == "duel":
        need(t["format"] == "show" and not m["bans"], "Дуэль недоступна.")
        pair = d["pair"]
        need(
            len(pair) == 2 and all(0 <= i < t["size"] for i in pair),
            "Выберите двух игроков.",
        )
        m.update(status="duel", pair=pair)
        t["scene"] = "duel"
        return "Дуэль началась"
    if action == "duel_point":
        need(
            m["status"] == "duel"
            and not ban_due(m)
            and len(m["duel"]) < 7
            and d["team"] in (0, 1),
            "Сначала завершите баны.",
        )
        m["duel"].append(d["team"])
        if ban_due(m):
            t["scene"] = "veto"
        return "Раунд дуэли · " + t["teams"][m["teams"][d["team"]]]["name"]
    if action == "ban":
        need(m["status"] == "duel" and ban_due(m), "Сейчас нет выбора карт.")
        card = d["map"]
        need(
            card in MAPS and card not in m["bans"] + [x["name"] for x in m["maps"]],
            "Карта уже исключена.",
        )
        m["bans"].append(card)
        if not ban_due(m):
            t["scene"] = "duel"
            if len(m["duel"]) == 7:
                m["map"] = next(
                    x
                    for x in MAPS
                    if x not in m["bans"] + [a["name"] for a in m["maps"]]
                )
                m.update(status="ready", admitted=False)
                t["scene"] = "teams"
        return "Бан · " + card
    if action == "result":
        if m.get("closing"):
            need(m["demo"], "Дождитесь архива демо или прикрепите файл вручную.")
        if t["live"]:
            need(
                not m["gap"]
                and time.time() - m["last"] <= 15
                and not m["paused"]
                and m["server_map"] == m["map"],
                "Сверьте связь с CS2 и состояние игры.",
            )
        result(t, m)
        return "Итог карты утверждён"
    need(not t["live"] and m["status"] == "playing", "Команда недоступна.")
    if action == "buy":
        m.update(phase="buy", fx={})
        if m["review"] == "requested":
            request(t, m, "pause")
        return "Начало закупки"
    need(not m["paused"], "Сначала завершите проверку.")
    if action == "round":
        m.update(phase="round", fx={})
        return "Раунд начался"
    if action == "point":
        need(d["team"] in (0, 1), "Выберите команду.")
        need(m["score"][d["team"]] < 99, "Достигнут лимит счёта.")
        m["score"][d["team"]] += 1
        m["fx"] = {}
        m["phase"] = "buy"
        if sum(m["score"]) == 12:
            m["side"] = 1
        if m["review"] == "requested":
            request(t, m, "pause")
        return "Раунд · " + t["teams"][m["teams"][d["team"]]]["name"]
    if action == "bomb":
        m.update(
            phase="round", fx={"type": "bomb", "end": time.time() + 40, "site": "A"}
        )
        return "Бомба установлена"
    if action == "mvp":
        m.update(
            fx={
                "type": "mvp",
                "end": time.time() + 6,
                "nick": t["teams"][m["teams"][0]]["players"][0]["nick"],
            }
        )
        return "Показан MVP"
    raise Conflict("Неизвестная команда.")
