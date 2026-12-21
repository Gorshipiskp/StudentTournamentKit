import ctypes
import os
import threading
import time
from http.server import HTTPServer
from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest

from apps.studio import camera, observer_input, practice, rules

CUE = "abcdef1122334455"


def test_single_application_and_observer_feedback(tmp_path):
    cfg = tmp_path
    secret = camera.setup(cfg)
    assert camera.setup(cfg) == secret
    assert (cfg / "stk_camera.cfg").read_text().endswith('bind "F8" "exec stk_focus"\n')
    assert secret in (cfg / "gamestate_integration_stk_camera.cfg").read_text()
    window = Mock()
    window.apply.return_value = "sent"
    with HTTPServer(("127.0.0.1", 0), camera.Telemetry) as server:
        server.secret = secret
        server.sample = None
        thread = threading.Thread(
            target=server.serve_forever, kwargs={"poll_interval": 0.03}
        )
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}/observer"
            client = camera.Station(cfg, window, server)
            first = {
                "id": CUE,
                "target": 0,
                "bot": True,
                "ttl": 1.5,
                "expected": camera.identity(CUE, "Jake"),
            }
            client.receive(first, time.monotonic())
            client.receive(first, time.monotonic())
            window.apply.assert_called_once_with()
            assert (
                (cfg / "stk_focus.cfg")
                .read_text()
                .endswith("spec_mode 1\nspec_player 0\n")
            )
            packet = {
                "auth": {"token": "invalid"},
                "provider": {"appid": 730, "steamid": "101"},
                "player": {"name": "Jake", "steamid": "0", "team": "T"},
            }
            with httpx.Client(trust_env=False) as api:
                assert api.post(url, json=packet).status_code == 403
                assert not client.report()["telemetry"]
                packet["auth"]["token"] = secret
                packet["player"]["name"] = "Other"
                assert api.post(url, json=packet).status_code == 200
                assert client.report()["result"] == "sent"
                packet["player"]["name"] = "Jake"
                assert api.post(url, json=packet).status_code == 200
                assert client.report()["result"] == "confirmed"
                packet["player"]["steamid"] = "101"
                api.post(url, json=packet).raise_for_status()
                client.receive(dict(first, id="b" * 16), time.monotonic())
                assert client.report()["result"] == "playing"
                assert window.apply.call_count == 1
        finally:
            server.shutdown()
            thread.join()


def test_expired_and_background_do_not_replay(tmp_path):
    win = Mock()
    win.apply.return_value = "background"
    c = camera.Station(tmp_path, win)
    cue = {"id": CUE, "target": "auto", "ttl": 1}
    c.receive(cue, time.monotonic() - 2)
    assert not list(tmp_path.iterdir())
    c.receive(cue, time.monotonic())
    assert c.report()["result"] == "expired"
    win.apply.assert_not_called()
    second = dict(cue, id="a" * 16)
    c.receive(second, time.monotonic())
    assert c.report()["result"] == "background"
    win.apply.return_value = "sent"
    c.receive(second, time.monotonic())
    assert win.apply.call_count == 1
    c.receive(dict(cue, id="b" * 16, target="bad"), time.monotonic())
    assert c.report()["result"] == "failed"
    assert win.apply.call_count == 1
    assert (tmp_path / "stk_focus.cfg").read_text().endswith("spec_autodirector 1\n")


def test_only_f8_in_foreground():
    window = object.__new__(observer_input.ObserverWindow)
    window.window = lambda: None
    window.send = Mock(return_value=2)
    assert window.apply() == "background"
    window.window = lambda: 99
    window.foreground = lambda: 119
    window.held = lambda key: 0
    assert window.apply() == "background"
    window.foreground = lambda: 99
    window.held = lambda key: 0x8000 if key == 0x11 else 0
    assert window.apply() == "busy"
    window.send.assert_not_called()
    window.held = lambda key: 0
    assert window.apply() == "sent"
    n, keys, size = window.send.call_args.args
    assert n == 2 and size == ctypes.sizeof(observer_input.Input)
    assert [
        (k.type, k.payload.keyboard.scan, k.payload.keyboard.flags) for k in keys
    ] == [(1, 0x42, 8), (1, 0x42, 10)]
    window.send.return_value = 0
    assert window.apply() == "failed"


@pytest.mark.skipif(os.name != "nt", reason="Win32 input structures")
def test_actual_win32_refuses_other_window(tmp_path):
    cfg = tmp_path / "game/csgo/cfg"
    cfg.mkdir(parents=True)
    exe = tmp_path / "game/bin/win64/cs2.exe"
    exe.parent.mkdir(parents=True)
    exe.touch()
    window = observer_input.ObserverWindow(cfg)
    window.send = Mock()
    assert window.apply() == "background"
    window.send.assert_not_called()
    assert ctypes.sizeof(observer_input.Input) == (
        40 if ctypes.sizeof(ctypes.c_void_p) == 8 else 28
    )
    (tmp_path / "steamcmd.exe").touch()
    with pytest.raises(ValueError):
        observer_input.ObserverWindow(cfg)


def test_target_must_be_live_and_match_original_player():
    t = practice.new()
    m = rules.current(t)
    m["last"] = time.time()
    m["roster"] = {"123": {"slot": 4, "alive": True, "weapon": "c4"}}
    practice.action(t, m, "focus", {"target": "bomb"})
    plan = practice.camera_plan(t, "")
    assert plan["target"] == 4 and plan["expected"] == camera.identity(
        plan["id"], "123"
    )
    assert practice.camera_plan(t, plan["id"]) is None
    m["roster"] = {"555": {"slot": 4, "alive": True}}
    assert practice.camera_plan(t, "") is None
    m["roster"]["555"]["alive"] = False
    with pytest.raises(rules.Conflict):
        practice.action(t, m, "focus", {"target": 4})
    practice.action(t, m, "focus", {"target": "auto"})
    assert practice.camera_plan(t, "")["target"] == "auto"
    t["focus"]["at"] -= 2
    assert practice.camera_plan(t, "") is None


def test_wrong_feedback_is_not_confirmation(tmp_path):
    sample = SimpleNamespace(sample=(time.perf_counter(), "Jake", "111", False))
    win = Mock()
    win.apply.return_value = "sent"
    station = camera.Station(tmp_path, win, sample)
    station.receive(
        {"id": CUE, "target": 3, "ttl": 1, "expected": camera.identity(CUE, "111")},
        time.monotonic(),
    )
    assert station.report()["result"] == "sent"
    sample.sample = (station.when, "Jake", "111", False)
    assert station.report()["result"] == "sent"
    sample.sample = (time.perf_counter(), "Other", "222", False)
    assert station.report()["result"] == "sent"
    sample.sample = (time.perf_counter(), "Changed name", "111", False)
    assert station.report()["result"] == "confirmed"


def test_find_client_in_secondary_library(tmp_path):
    steam, library = tmp_path / "steam", tmp_path / "my library"
    (steam / "steamapps").mkdir(parents=True)
    assert camera.find_client(steam) is None
    game = library / "steamapps/common/Counter-Strike Global Offensive/game"
    (game / "csgo/cfg").mkdir(parents=True)
    (game / "bin/win64").mkdir(parents=True)
    (game / "bin/win64/cs2.exe").touch()
    path = str(library).replace("\\", "\\\\")
    (steam / "steamapps/libraryfolders.vdf").write_text(
        f'"path"  "{path}"', encoding="utf-8"
    )
    assert camera.find_client(steam) == game / "csgo/cfg"
