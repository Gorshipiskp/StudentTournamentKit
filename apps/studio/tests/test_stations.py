import hashlib
import time
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from apps.studio import agent, bridge, camera, highlights, obs_tools, practice, rules
from apps.studio.main import create_app


def heartbeat(seq=1):
    return {
        "timestamp": datetime.now(UTC).isoformat(),
        "sequence": seq,
        "type": "heartbeat",
        "payload": {
            "bridge_version": "0.6.0",
            "phase": "warmup",
            "map": "de_dust2",
            "paused": False,
            "allowlist": [],
            "players": [
                {
                    "name": "Bot " + str(i),
                    "slot": i,
                    "hp": 100,
                    "alive": True,
                    "details": True,
                    "is_bot": True,
                    "side": "team_a" if i < 5 else "team_b",
                    "money": 1000,
                }
                for i in range(10)
            ],
        },
    }


def test_agents_and_archive(tmp_path, monkeypatch):
    for k in ("SERVER_ID", "BRIDGE_SECRET", "BRIDGE_URL", "DATABASE_URL"):
        monkeypatch.delenv("STUDIO_" + k, raising=False)
    with TestClient(
        create_app(tmp_path, owner="abc" * 10), base_url="http://localhost"
    ) as c:

        def auth(key):
            return {"Authorization": "Bearer " + key}

        c.headers.update(
            auth(c.post("/session", json={"password": "abc" * 10}).json()["token"])
        )
        cup = c.post("/cups", json={"practice": True}).json()["id"]
        path = "/cups/" + cup

        def state():
            return c.get(path).json()["cup"]

        mid = state()["matches"][0]["id"]
        keys = {
            role: auth(
                c.post(path + "/links", json={"match": mid, "role": role}).json()[
                    "token"
                ]
            )
            for role in (
                "server",
                "judge",
                "operator",
                "director",
                "camera",
                "agent",
                "overlay",
            )
        }

        def post(data, role="server", expected=200):
            r = c.post(
                path + "/station",
                headers=keys[role],
                json={"match": mid, "session": "1" * 16, **data},
            )
            assert r.status_code == expected, r.text
            return r.json()

        def act(kind, role=None, code=200, **data):
            r = c.post(
                path + "/action",
                headers=keys[role] if role else {},
                json={
                    "key": rules.uid(),
                    "version": state()["version"],
                    "action": kind,
                    **data,
                },
            )
            assert r.status_code == code, r.text

        for kind in ("agent", "overlay"):
            route = path + "/obs/invite/" + kind
            assert c.get(route, headers=keys[kind]).json() == {"match": mid}
            assert c.get(route, headers=keys["judge"]).status_code == 401
            assert c.get(route).status_code == 401
        assert (
            c.get(path + "/obs/invite/agent", headers=keys["overlay"]).status_code
            == 401
        )
        post({"events": [heartbeat()]}, "judge", 401)
        post({"events": [heartbeat()]}, "overlay", 401)
        act("scene", "operator", 401, scene="game")
        act("shutdown", "director", 401)
        act("admit", None, 409)
        cmd = post({"events": [heartbeat()]})["command"]
        assert cmd["type"] == "StartDemo"
        assert not c.app.state.store.waiting()
        post({"session": "2" * 16}, expected=409)
        post({"ack": {**cmd, "ok": True}})
        act("start")
        before = state()
        act("focus", "operator", target=4)
        assert state()["version"] == before["version"]
        assert state()["rev"] > before["rev"]
        cue = post({}, "camera")["focus"]
        assert cue["target"] == 4 and 0 < cue["ttl"] <= 1.5
        assert cue["expected"] == camera.identity(cue["id"], "Bot 4")
        version = state()["version"]
        report = {
            "automatic": True,
            "telemetry": True,
            "cue": cue["id"],
            "result": "sent",
        }
        assert post({"camera": report}, "camera")["focus"] is None
        post({"camera": report, "session": "2" * 16}, "camera", 409)
        post({"camera": report}, "operator", 401)
        status = c.get(path, headers=keys["operator"]).json()
        assert status["camera"] == report
        assert "expected" not in status["cup"]["focus"]
        report["result"] = "confirmed"
        post({"camera": report}, "camera")
        assert (
            c.get(
                path + "?since=" + str(state()["rev"]), headers=keys["operator"]
            ).json()["camera"]
            == report
        )
        assert "camera" not in c.get(path, headers=keys["judge"]).json()
        assert "focus" not in c.get(path, headers=keys["overlay"]).json()["cup"]
        assert state()["version"] == version
        c.post(
            path + "/links", json={"match": mid, "role": "camera", "revoke": True}
        ).raise_for_status()
        post({"camera": report}, "camera", 401)
        act("focus", "operator", 409, target="1;quit")
        c.post(
            path + "/obs",
            json={"match": mid, "record": True, "duration": 25000},
            headers=keys["agent"],
        ).raise_for_status()
        act("mark", "operator")
        assert 25 <= state()["matches"][0]["marks"][0]["obs_seconds"] < 28
        act("review", "judge")
        act("pause", "judge")
        p = post({})["command"]
        assert p["type"] == "PauseMatch"
        h = heartbeat(2)
        h["payload"].update(phase="freeze", paused=True)
        post({"ack": {**p, "ok": True}, "events": [h]})
        assert state()["matches"][0]["paused"]
        act("resume", "judge")
        p = post({})["command"]
        h = heartbeat(3)
        h["payload"].update(phase="live", paused=False)
        score = heartbeat(4)
        score.update(type="round_end")
        score["payload"].update(score={"team_a": 1, "team_b": 0}, phase="freeze")
        post({"ack": {**p, "ok": True}, "events": [h, score]})
        act("close_map")
        p = post({})["command"]
        assert p["type"] == "StopDemo"
        assert post({"ack": {**p, "ok": True}})["upload"] == cmd["id"]
        act("result", None, 409)
        raw = b"PBDEMS2\0" + b"0" * 2048
        route = path + "/demo/" + mid
        upload = {"file": ("a.dem", raw)}
        assert c.post(route, headers=keys["judge"], files=upload).status_code == 401
        assert c.post(route, headers=keys["server"], files=upload).status_code == 409
        dig = hashlib.sha256(raw).hexdigest()
        assert (
            c.post(
                route, headers={**keys["server"], "X-STK-Sha256": dig}, files=upload
            ).json()["sha256"]
            == dig
        )
        act("result")
        assert state()["champion"] == 0
        act("shutdown")
        assert post({})["stop"]
        c.post(
            path + "/links", json={"role": "server", "match": mid, "revoke": True}
        ).raise_for_status()
        post({}, expected=401)


def test_remote_roles_and_obs_preflight(tmp_path, monkeypatch):
    monkeypatch.delenv("STUDIO_DATABASE_URL", raising=False)
    app = create_app(tmp_path, owner="abc" * 10, workers=False)
    with TestClient(app, base_url="http://localhost") as owner:
        token = owner.post("/session", json={"password": "abc" * 10}).json()["token"]
        owner.headers.update({"Authorization": "Bearer " + token})
        cup = owner.post("/cups", json={"practice": True}).json()["id"]
        path = "/cups/" + cup
        mid = owner.get(path).json()["cup"]["matches"][0]["id"]

        def invite(role):
            return owner.post(
                path + "/links", json={"match": mid, "role": role}
            ).json()["token"]

        for role, host in [
            ("director", "192.168.1.2"),
            ("operator", "192.168.1.2"),
            ("judge", "192.168.1.3"),
        ]:
            browser = TestClient(app, base_url="http://localhost", client=(host, 3000))
            browser.headers.update({"Authorization": "Bearer " + invite(role)})
            assert browser.get(path).json()["role"] == role
            browser.close()
        presence = owner.get(path).json()["stations"]
        assert presence["addresses"] == 2
        assert set(presence["roles"]) == {"director", "operator", "judge"}

        api = TestClient(app, base_url="http://localhost" + path + "/")
        api.headers.update({"Authorization": "Bearer " + invite("agent")})
        board = f"http://localhost/?cup={cup}&source=obs#access={invite('overlay')}"
        agent.verify_invite(api, mid)
        agent.verify_invite(api, mid, board)
        with pytest.raises(PermissionError):
            agent.verify_invite(api, "0" * 16)
        owner.post(
            path + "/links", json={"role": "overlay", "match": mid, "revoke": True}
        ).raise_for_status()
        with pytest.raises(PermissionError):
            agent.verify_invite(api, mid, board)
        assert "agent" not in owner.get(path).json()["stations"]["roles"]
        api.close()


def test_separated_roster_and_admission():
    t = practice.new()
    m = rules.current(t)
    h = heartbeat()
    bridge.ingest(t, {**h, "match_id": m["id"]})
    assert m["side"] == 0 and m["admitted"]
    rows = h["payload"]["players"]
    for row in rows:
        row["side"] = "team_a" if row["side"] == "team_b" else "team_b"
    practice.roster(t, m, rows)
    assert m["side"] == 1
    rows[0]["is_bot"] = False
    practice.roster(t, m, rows)
    assert m["side"] is None and not m["admitted"]
    # No signed command may be routed to a tournament server.
    bridge.deliver(None, t, "", "")


def test_spectator_file(tmp_path):
    camera.spectator(tmp_path, {"target": 5})
    f = tmp_path / "stk_focus.cfg"
    assert f.read_text().endswith("spec_player 5\n")
    camera.spectator(tmp_path, {"target": "auto"})
    assert "spec_autodirector 1" in f.read_text()
    with pytest.raises(ValueError):
        camera.spectator(tmp_path, {"target": "1\nquit"})
    f.write_text("custom")
    with pytest.raises(ValueError):
        camera.spectator(tmp_path, {"target": 5})


def test_moments():
    deaths = [
        {
            "tick": 64 * i,
            "attacker_steamid": "101",
            "user_steamid": str(200 + i),
            "attacker_name": "F",
            "weapon": "glock",
        }
        for i in range(1, 6)
    ]
    clips = highlights.analyze(deaths, [], [{"tick": 100}], [{"tick": 100 + 39 * 64}])
    assert {"Эйс", "Обезвреживание в последние секунды"} <= {c["label"] for c in clips}
    assert highlights.select(clips)[0]["player"] == "F"
    for row in deaths:
        row["attacker_steamid"] = None
    assert not any(c["label"] == "Эйс" for c in highlights.analyze(deaths, [], [], []))


def test_replay_roundtrip(tmp_path):
    path = tmp_path / "test.mkv"
    path.touch()
    calls = []

    def obs(method, **kw):
        calls.append((method, kw))
        if method == "GetLastReplayBufferReplay":
            return {"savedReplayPath": str(path) if len(calls) > 1 else ""}
        if method == "GetMediaInputStatus":
            return {"mediaState": "OBS_MEDIA_STATE_ENDED"}
        return {}

    rep = obs_tools.Replays()
    plan = {"save": "x", "scene": "game"}
    names = {"game": "G"}
    assert not rep.advance(obs, plan, "G", True, names)
    assert rep.saved == "x"
    plan["replay"] = {"clip": "x", "id": "y"}
    assert rep.advance(obs, plan, "G", True, names)
    rep.started = time.monotonic() - 5
    assert rep.advance(obs, plan, obs_tools.REPLAY, True, names)
    assert calls[-1] == ("SetCurrentProgramScene", {"sceneName": "G"})
    assert not rep.advance(obs, plan, "G", True, names)
    assert len([c for c in calls if c[0] == "SaveReplayBuffer"]) == 1
