import hashlib
import json
import os
import secrets
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

import httpx
import pytest
from fastapi.testclient import TestClient

from apps.studio import agent, bridge, practice
from apps.studio import rules as r
from apps.studio.main import create_app
from apps.studio.store import Store


@pytest.fixture
def client(tmp_path, monkeypatch):
    for key in list(os.environ):
        if key.startswith("STUDIO_") and not key.startswith("STUDIO_TEST_"):
            monkeypatch.delenv(key)
    monkeypatch.setenv("STUDIO_BRIDGE_SECRET", "x" * 32)
    monkeypatch.setenv("STUDIO_BRIDGE_URL", "http://127.0.0.1:27099")
    monkeypatch.setenv("STUDIO_SERVER_ID", "s")
    app = create_app(
        tmp_path,
        os.getenv("STUDIO_TEST_MYSQL"),
        owner="test-" + "a" * 19,
        workers=False,
    )
    with TestClient(app, base_url="http://localhost") as c:
        assert c.get("/cups").status_code == 401
        c.headers.update(
            auth(
                c.post("/session", json={"password": "test-" + "a" * 19}).json()[
                    "token"
                ]
            )
        )
        yield c


def auth(token):
    return {"Authorization": "Bearer " + token}


def draft(count=2, fmt="bo1", live=False):
    t = r.create("Кубок", count, 1, live, fmt)
    for i in range(count):
        r.execute(
            t,
            "team",
            {
                "index": i,
                "name": "Группа " + str(i),
                "players": [
                    {"nick": "A" + str(i), "steam": str(76561198000000000 + i)}
                ],
            },
        )
    r.execute(t, "seed", {})
    return t


def add_cup(c, t=None):
    t = t or r.create("Матч", 4, 5, demo=True)
    c.app.state.store.create(t)
    return "/cups/" + t["id"]


def command(client, path, name, version=0, token=None, expect=200, **body):
    res = client.post(
        path + "/action",
        json={"key": secrets.token_hex(12), "action": name, "version": version, **body},
        headers=auth(token) if token else {},
    )
    assert res.status_code == expect, res.text
    return res.json()


def invite(client, path, role):
    cup = client.get(path).json()["cup"]
    return client.post(
        path + "/links", json={"role": role, "match": r.current(cup)["id"]}
    ).json()["token"]


@pytest.mark.parametrize("count", range(2, 17))
def test_knockout(count):
    t = draft(count)
    assert len(t["matches"]) == count - 1
    while True:
        m = r.current(t)
        assert len(set(m["teams"])) == 2 and None not in m["teams"]
        for a in ("start", "point", "result"):
            r.execute(t, a, {"team": 0})
        if t["champion"] is not None:
            break
        r.execute(t, "next", {})
    assert t["champion"] == 0
    assert all(m["status"] == "done" for m in t["matches"])


@pytest.mark.parametrize(
    "fmt,wins,champion",
    [("bo3", [0, 0], 0), ("bo5", [0, 1, 1, 0, 1], 1), ("show", [1, 1, 0], 1)],
)
def test_series(fmt, wins, champion):
    t = draft(fmt=fmt)
    for winner in wins:
        m = r.current(t)
        if fmt == "show":
            r.execute(t, "duel", {"pair": [0, 0]})
            for i in range(7):
                r.execute(t, "duel_point", {"team": i % 2})
                while m["status"] == "duel" and r.ban_due(m):
                    available = [
                        x
                        for x in r.MAPS
                        if x not in m["bans"] + [x["name"] for x in m["maps"]]
                    ]
                    r.execute(t, "ban", {"map": available[0]})
        r.execute(t, "start", {})
        with pytest.raises(r.Conflict):
            r.execute(t, "result", {})
        r.execute(t, "point", {"team": winner})
        r.execute(t, "result", {})
    assert t["champion"] == champion
    assert len({x["name"] for x in m["maps"]}) == len(wins)


def test_judge(client):
    path = add_cup(client)
    key = invite(client, path, "judge")
    command(client, path, "review", token=key)
    command(client, path, "result", 1, expect=409)
    command(client, path, "buy", 1)
    command(client, path, "forfeit", 2, token=key, loser=0)
    command(client, path, "next", 3)
    assert client.get(path, headers=auth(key)).status_code == 401
    assert client.get(path).json()["cup"]["matches"][2]["teams"][0] == 1


def test_concurrent_clicks(client):
    path = add_cup(client)

    def click(i):
        return client.post(
            path + "/action",
            json={"action": "point", "team": 1, "key": f"attempt-{i}", "version": 0},
        ).status_code

    with ThreadPoolExecutor(6) as pool:
        assert sorted(pool.map(click, range(6))) == [200, 409, 409, 409, 409, 409]
    data = {"action": "point", "team": 0, "key": "repeat-1", "version": 1}
    for applied in [True, False]:
        assert client.post(path + "/action", json=data).json() == {"applied": applied}
    assert r.current(client.get(path).json()["cup"])["score"] == [11, 9]


def test_roles_and_revocation(client):
    t = draft(live=True)
    path = add_cup(client, t)
    key = invite(client, path, "director")
    view = client.get(path, headers=auth(key)).json()
    assert "steam" not in json.dumps(view)
    command(client, path, "score", token=key, expect=401)
    command(client, path, "scene", token=key, scene="teams")
    assert client.get(path + "/protocol", headers=auth(key)).status_code == 401
    client.post(
        path + "/links",
        json={"role": "director", "match": r.current(t)["id"], "revoke": True},
    ).raise_for_status()
    assert client.get(path, headers=auth(key)).status_code == 401
    client.post("/logout").raise_for_status()
    assert client.get("/cups").status_code == 401


def test_media_permissions(client):
    t = draft(live=True)
    path = add_cup(client, t)
    channel = "stk/" + r.current(t)["id"]
    for role, action in (("watch", "read"), ("publish", "publish")):
        token = invite(client, path, role)
        data = {"token": token, "action": action, "path": channel}
        assert client.post("/media/auth", json=data).status_code == 200
        assert (
            client.post("/media/auth", json={**data, "path": channel + "x"}).status_code
            == 409
        )
        assert (
            client.post("/media/auth", json={**data, "action": "playback"}).status_code
            == 409
        )


def test_rollback(client):
    path = add_cup(client, draft())
    command(client, path, "start")
    command(client, path, "score", 1, score=[10, 10], reason="сверка")
    command(client, path, "result", 2, expect=409)
    assert client.get(path).json()["cup"]["version"] == 2
    assert client.get(path + "?since=2").json().keys() == {"now"}


def test_archive(client):
    t = draft(fmt="bo3")
    path = add_cup(client, t)
    mid = r.current(t)["id"]
    for i, a in enumerate(("start", "point", "result")):
        command(client, path, a, i, team=0)
    url = path + "/demo/" + mid
    assert client.post(url, files={"file": ("a.dem", b"x" * 4096)}).status_code == 409
    raw = b"PBDEMS2\0" + os.urandom(2048)
    assert client.post(url, files={"file": ("a.dem", raw)}).status_code == 200
    assert client.post(url, files={"file": ("a.dem", raw)}).status_code == 409
    demo = r.current(client.get(path).json()["cup"])["maps"][0]["demo"]
    assert hashlib.sha256(raw).hexdigest() == demo["sha256"]
    assert client.get("/archive/" + demo["key"]).content == raw


def send(
    client,
    t,
    seq,
    kind="heartbeat",
    secret="x" * 32,
    expect=200,
    timestamp=None,
    **data,
):
    m = r.current(t)
    obj = {
        "server_id": "s",
        "sequence": seq,
        "match_id": m["id"],
        "event_id": str(seq),
        "timestamp": timestamp or datetime.now(UTC).isoformat(),
        "type": kind,
        "payload": data,
    }
    raw = json.dumps(obj).encode()
    res = client.post(
        "/api/v1/internal/cs2/events",
        content=raw,
        headers={"X-STK-Signature": bridge.signature(secret, raw)},
    )
    assert res.status_code == expect, res.text
    return res.json()


def heartbeat(t, flip=False, paused=False):
    ids = r.admit_ids(t, r.current(t))
    return {
        "map": "de_mirage",
        "phase": "freeze",
        "paused": paused,
        "allowlist": ids,
        "players": [
            {
                "steam_id": s,
                "side": ["team_a", "team_b"][i ^ flip],
                "money": 1200,
                "hp": 100,
                "alive": True,
                "weapon": "ak47",
            }
            for i, s in enumerate(ids)
        ],
    }


def test_stale_side_swap_and_gap(client):
    t = draft(live=True)
    path = add_cup(client, t)
    command(client, path, "start", expect=409)
    send(client, t, 1, secret="wrong", expect=401)
    send(client, t, 1, **heartbeat(t))
    assert send(client, t, 1, **heartbeat(t))["applied"] is False
    command(client, path, "start")
    send(client, t, 2, "round_end", score={"team_a": 1, "team_b": 0})
    send(client, t, 3, **heartbeat(t, True))
    send(client, t, 4, "round_end", score={"team_a": 0, "team_b": 2})
    send(client, t, 6, "round_end", score={"team_a": 1, "team_b": 2})
    assert not send(client, t, 5, "round_end", score={"team_a": 9, "team_b": 0})[
        "applied"
    ]
    value = client.get(path).json()["cup"]
    m = r.current(value)
    assert m["gap"] and m["score"] == [2, 0]
    command(client, path, "result", value["version"], expect=409)
    command(
        client,
        path,
        "score",
        value["version"],
        score=[2, 1],
        reason="Проверка двух сторон",
    )


@pytest.mark.parametrize("ok", [False, True])
def test_pause_needs_confirmation(client, monkeypatch, ok):
    t = draft(live=True)
    db = client.app.state.store
    path = add_cup(client, t)
    send(client, t, 1, **heartbeat(t))
    command(client, path, "start")
    command(client, path, "review", 1)
    send(client, t, 2, "round_start", phase="freeze")

    def reply(url, content, **kwargs):
        command = json.loads(content)
        assert command["type"] == "PauseMatch"
        return httpx.Response(
            200,
            json={
                "status": "confirmed" if ok else "failed",
                "command_id": command["command_id"],
            },
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(bridge.httpx, "post", reply)
    bridge.deliver(db, db.get(t["id"]), "http://localhost", "x" * 32)
    m = r.current(db.get(t["id"]))
    assert not m["paused"] and m["review"] == "requested"
    assert bool(m["error"]) != ok
    if ok:
        send(client, t, 3, **heartbeat(t, paused=True))
        assert r.current(db.get(t["id"]))["review"] == "paused"


def test_obs_feedback(client):
    t = draft(live=True)
    path = add_cup(client, t)
    token = invite(client, path, "agent")
    command(client, path, "scene", scene="teams")

    class Fake:
        def __init__(self):
            self.calls = []

        def send(self, s):
            self.data = json.loads(s)["d"]

        def recv(self, timeout):
            self.calls.append(self.data["requestType"])
            return json.dumps(
                {
                    "op": 7,
                    "d": {
                        "requestId": self.data["requestId"],
                        "requestStatus": {"result": True},
                        "responseData": {
                            "outputActive": True,
                            "currentProgramSceneName": "waiting",
                        },
                    },
                }
            )

    ws = Fake()
    client.headers.update(auth(token))
    agent.sync(ws, client, path + "/obs", r.current(t)["id"], {s: s for s in r.SCENES})
    assert ws.data["requestData"] == {"sceneName": "teams"}
    assert client.app.state.store.get(t["id"])["obs"]["scene"] == "waiting"


def test_local_persistence(tmp_path):
    url = "sqlite:///" + (tmp_path / "test.sqlite").as_posix()
    first = Store(url)
    t = draft()
    first.create(t)
    first.db.dispose()
    second = Store(url)
    assert second.get(t["id"]) == t
    second.db.dispose()


def test_demo_command_lifecycle(client, monkeypatch):
    t = draft(live=True)
    path = add_cup(client, t)
    db = client.app.state.store
    send(client, t, 1, **heartbeat(t))

    def accept(url, content, **kwargs):
        cmd = json.loads(content)
        assert cmd["type"] in ("StartDemo", "StopDemo")
        return httpx.Response(
            200,
            json={"status": "confirmed", "command_id": cmd["command_id"]},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(bridge.httpx, "post", accept)
    command(client, path, "record")
    bridge.deliver(db, db.get(t["id"]), "http://localhost", "x" * 32)
    assert r.current(db.get(t["id"]))["recording"].endswith(".dem")
    command(client, path, "load", 2, expect=409)
    command(client, path, "stop_record", 2)
    bridge.deliver(db, db.get(t["id"]), "http://localhost", "x" * 32)
    assert not r.current(db.get(t["id"]))["recording"]


def test_branding(client):
    import base64

    raw = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    )
    assert (
        client.post("/badges", files={"file": ("partial.png", raw[:32])}).status_code
        == 409
    )
    reply = client.post("/badges", files={"file": ("logo.png", raw)})
    assert client.get("/badges/" + reply.json()["badge"]).content == raw
    assert (
        client.post("/badges", files={"file": ("bad.png", b"bad")}).status_code == 409
    )


def test_local_mode_denies_nonlocal_users(tmp_path, monkeypatch):
    monkeypatch.delenv("STUDIO_DATABASE_URL", raising=False)
    with TestClient(
        create_app(tmp_path, owner="", workers=False), base_url="http://localhost"
    ) as c:
        assert c.get("/cups").status_code == 403


def test_expired_key(client):
    t = draft()
    path = add_cup(client, t)
    key = client.app.state.store.issue("judge", t["id"], r.current(t)["id"], hours=-1)
    assert client.get(path, headers=auth(key)).status_code == 401


def test_schedule(client):
    path = add_cup(client, draft(3))
    command(client, path, "schedule", index=1, seconds=1800000000)
    assert client.get(path).json()["cup"]["matches"][1]["scheduled"] == 1800000000
    command(client, path, "schedule", 1, index=-1, seconds=100, expect=409)


def test_outbox_recovered(tmp_path):
    url = "sqlite:///" + (tmp_path / "restart.sqlite").as_posix()
    first = Store(url)
    t = draft(live=True)
    first.create(t)
    first.create(draft())
    first.change(t["id"], lambda cup: r.execute(cup, "admit", {}))
    first.db.dispose()
    second = Store(url)
    assert [cup["id"] for cup in second.waiting()] == [t["id"]]
    second.change(t["id"], lambda cup: r.confirmed(cup, r.current(cup)))
    assert not second.waiting()
    second.db.dispose()


def test_event_time_and_bomb_clock(client):
    t = draft(live=True)
    path = add_cup(client, t)
    send(client, t, 1, timestamp="2020-01-01T00:00:00Z", expect=409, **heartbeat(t))
    send(client, t, 1, **heartbeat(t))
    command(client, path, "start")
    send(
        client,
        t,
        2,
        **heartbeat(t),
        bomb={"active": True, "duration": 35, "seconds": 12, "site": "B"},
    )
    state = r.current(client.get(path).json()["cup"])
    assert state["fx"] == {
        "type": "bomb",
        "end": state["last"] + 12,
        "site": "B",
        "duration": 35,
    }
    send(client, t, 3, **heartbeat(t), bomb={"active": False})
    assert not r.current(client.get(path).json()["cup"])["fx"]


def test_access_window_and_privacy(client):
    t = draft(live=True)
    path = add_cup(client, t)
    mid = r.current(t)["id"]
    link = path + "/links"
    data = {"role": "watch", "match": mid}
    assert client.post(link, json={**data, "hours": 48}).status_code == 409
    token = client.post(link, json={**data, "hours": 1}).json()["token"]
    assert client.get(link).json()["counts"] == {"watch": 1}
    assert client.get(link, headers=auth(token)).status_code == 401
    cup = client.get(path, headers=auth(token)).json()["cup"]
    assert not {"ready", "obs", "staff"} & cup.keys()
    assert not {"pending", "roster", "demo", "error"} & r.current(cup).keys()
    client.post(link, json={**data, "revoke": True}).raise_for_status()
    assert client.get(link).json()["counts"] == {}
    assert client.get(path, headers=auth(token)).status_code == 401


def test_design_owner_only_and_strict_values(client):
    path = add_cup(client)
    theme = {
        "left": "#3456aa",
        "right": "#fedcba",
        "accent": "#ffbb33",
        "players": True,
        "weapons": True,
        "money": False,
        "bottom": True,
        "caption": "Клуб",
    }
    command(
        client,
        path,
        "design",
        token=invite(client, path, "director"),
        design=theme,
        expect=401,
    )
    for wrong in ({"money": "yes"}, {"caption": "X" * 33}, {"left": "invalid"}):
        command(client, path, "design", design={**theme, **wrong}, expect=409)
    command(client, path, "design", design={**theme, "custom": "unused"})
    assert client.get(path).json()["cup"]["design"] == theme


def test_request_limits(client):
    assert client.post("/cups", json={"name": "X" * (256 * 1024)}).status_code == 413
    assert (
        client.post(
            "/cups", json={"demo": True}, headers={"sec-fetch-site": "cross-site"}
        ).status_code
        == 403
    )
    assert client.get("/health").headers["x-content-type-options"] == "nosniff"


def test_role_cannot_use_another_cup(client):
    first = add_cup(client)
    other = add_cup(client)
    token = invite(client, first, "judge")
    assert client.get(other, headers=auth(token)).status_code == 401
    command(client, other, "review", token=token, expect=401)
    assert client.get(other).json()["cup"]["version"] == 0


def test_roster_bot_and_unavailable_details():
    t = {"teams": [{"players": [{"steam": sid}]} for sid in ("a", "b")]}
    m = {"teams": [0, 1]}
    rows = [
        {"steam_id": "a", "side": "team_a", "details": False, "hp": 0},
        {"steam_id": "b", "side": "team_b", "hp": 42, "money": 1150},
    ]
    bridge.players(t, m, rows)
    assert m["roster"]["a"] == {} and m["roster"]["b"]["hp"] == 42
    assert m["side"] == 0
    rows[1]["is_bot"] = True
    bridge.players(t, m, rows)
    assert m["side"] is None and "b" not in m["roster"]


@pytest.mark.parametrize("fmt", ["bo3", "bo5"])
def test_series_next_map_has_independent_gotv_and_marks(client, fmt):
    t = draft(fmt=fmt, live=True)
    m = r.current(t)
    stamp = time.time()
    old = m["id"]
    m.update(
        status="playing",
        score=[13, 9],
        admitted=True,
        auto_demo=True,
        server_map=m["map"],
        last=stamp,
        scheduled=1000,
        record_id="f" * 16,
        record_at=stamp - 12,
        started_at=stamp - 10,
        stopped_at=stamp,
        closing=True,
        marks=[{"label": "Первая карта"}],
        demo={"key": "a" * 16},
        plugin="old",
    )
    t.update(
        obs={"buffer": True, "at": stamp},
        ready={"audio": True},
        save_at=stamp,
        save_clip="a" * 16,
        replay={"at": stamp},
        focus={"target": 0, "match": old},
    )
    path = add_cup(client, t)
    revoked = invite(client, path, "judge")
    command(client, path, "result")
    assert client.get(path, headers=auth(revoked)).status_code == 401
    state = client.app.state.store.get(t["id"])
    current = r.current(state)
    assert current["id"] != old and current["score"] == [0, 0]
    assert current["scheduled"] == 1000 and current["auto_demo"]
    assert current["maps"][0]["marks"] == m["marks"]
    assert current["maps"][0]["started_at"] == stamp - 10
    assert current["maps"][0]["demo"] == m["demo"]
    assert not {
        "record_id",
        "stopped_at",
        "record_at",
        "started_at",
        "marks",
        "closing",
        "plugin",
    }.intersection(current)
    assert not {"save_at", "save_clip", "replay", "focus"}.intersection(state)
    assert not state["ready"] and not state["obs"]
    assert practice.plan(state)["upload"] is None
    operator = invite(client, path, "operator")
    response = client.get(path, headers=auth(operator)).json()["cup"]
    assert "marks" not in r.current(response)["maps"][0]
    send(client, state, 1, **{**heartbeat(state), "map": "de_" + current["map"]})
    second = r.current(client.app.state.store.get(t["id"]))
    assert second["pending"]["kind"] == "record"
    assert second["pending"]["id"] != "f" * 16


def test_catalog_is_explicit_and_searchable_without_sending_rosters(client):
    t = draft(live=True)
    add_cup(client, t)
    summary = next(c for c in client.get("/cups").json()["cups"] if c["id"] == t["id"])
    assert summary["state"] == "ready" and summary["teams"] == ["Группа 0", "Группа 1"]
    assert summary["registered"] == summary["total"] == 2
    assert "7656119" not in json.dumps(summary)


def test_mark_does_not_invalidate_judge_action(client):
    t = r.create("Кубок", 4, 5, demo=True)
    path = add_cup(client, t)
    operator = invite(client, path, "operator")
    judge = invite(client, path, "judge")
    command(client, path, "mark", token=operator)
    command(client, path, "review", token=judge)
    m = r.current(client.get(path).json()["cup"])
    assert m["review"] == "requested" and len(m["marks"]) == 1


def test_rehearsal_score_correction_updates_sides():
    t = draft()
    r.execute(t, "start", {})
    for score, side in [([6, 6], 1), ([6, 4], 0)]:
        r.execute(t, "score", {"score": score, "reason": "Сверка"})
        assert r.current(t)["side"] == side


def test_recording_cannot_start_before_duels(client):
    t = draft(live=True, fmt="show")
    m = r.current(t)
    m["auto_demo"] = True
    path = add_cup(client, t)
    send(client, t, 1, **heartbeat(t))
    assert not r.current(client.get(path).json()["cup"])["pending"]
    command(client, path, "record", expect=409)
    command(client, path, "duel", pair=[0, 0])


@pytest.mark.parametrize("state", ["missing", "stale", "playing", "ready"])
def test_replay_needs_recent_idle_obs(client, state):
    t = draft(live=True)
    m = r.current(t)
    m.update(status="playing")
    t.update(scene="game", save_clip="a" * 16)
    t["obs"] = {
        "saved": t["save_clip"],
        "replaying": state == "playing",
        "record": True,
    }
    if state != "missing":
        t["obs"]["at"] = time.time() - (60 if state == "stale" else 0)
    path = add_cup(client, t)
    assert client.get(path).status_code == 200
    command(client, path, "replay", expect=200 if state == "ready" else 409)
    if state == "missing":
        command(client, path, "mark")
        assert (
            r.current(client.get(path).json()["cup"])["marks"][0]["obs_seconds"] is None
        )


def test_archive_rejects_upload_during_recording(client):
    t = draft(live=True)
    m = r.current(t)
    m.update(recording="studio_test.dem", status="playing")
    path = add_cup(client, t)
    raw = b"PBDEMS2\0" + bytes(1400)
    assert (
        client.post(
            path + "/demo/" + m["id"], files={"file": ("test.dem", raw)}
        ).status_code
        == 409
    )
    assert not r.current(client.get(path).json()["cup"])["demo"]


def test_stopped_warmup_record_can_be_kept_without_blocking_start(client):
    t = draft(live=True)
    m = r.current(t)
    m.update(auto_demo=True, stopped_at=time.time(), record_id="f" * 16)
    path = add_cup(client, t)
    send(client, t, 1, **heartbeat(t))
    command(client, path, "map", map="nuke", expect=409)
    command(client, path, "start", expect=409)
    command(client, path, "auto_demo")
    command(client, path, "auto_demo", 1, expect=409)
    command(client, path, "start", 1)
    playing = r.current(client.get(path).json()["cup"])
    assert playing["status"] == "playing" and playing["stopped_at"]
