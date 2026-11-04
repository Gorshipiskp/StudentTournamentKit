"""Решения приёма сборки: что ставить, чего не трогать, когда ждать."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))

from live_receive.apply import apply_role
from live_receive.decide import (
    agent_may_swap,
    bridge_window,
    overlay_action,
    page_may_reload,
    watch_may_reload,
)
from live_receive.files import (
    bridge_names_to_copy,
    checksum_ok,
    deploy_tree,
    install_bridge,
    safe_extract,
    sha256_file,
)
from live_receive.manifest import classify
from live_receive.rcon import encode_packet
from live_receive.state import acquire_lock, needs_work, release_lock, write_state, read_state


def test_classify_splits_schema_from_pages() -> None:
    found = classify(
        [
            "apps/api/alembic/versions/0009_add.py",
            "apps/api/app/main.py",
            "apps/dashboard/src/App.svelte",
            "infra/mediamtx/mediamtx.yml",
        ]
    )
    assert found["schema_blocked"] is True
    assert found["api"]["apply"] is False
    assert found["static"]["director"] is True
    assert "agent" not in found
    assert any("mediamtx" in p for p in found["ignored"])


def test_classify_bridge_skips_config_only() -> None:
    assert "bridge" not in classify(["infra/game-server/plugins/STK.Bridge/config.json"])
    assert classify(["infra/game-server/plugins/STK.Bridge/PlayerAllowlist.cs"])["bridge"]["apply"] is True


def test_shared_page_code_updates_every_screen() -> None:
    found = classify(["packages/live-page/livePage.ts"])
    assert found["static"] == {"overlay": True, "watch": True, "director": True, "judge": True}


def test_overlay_waits_on_ingame_and_during_cut() -> None:
    assert overlay_action(scene="ingame", cut_armed=False, tech_pause=False) == "wait"
    assert overlay_action(scene="ingame", cut_armed=False, tech_pause=True) == "now"
    assert overlay_action(scene="break", cut_armed=True, tech_pause=False) == "wait"
    assert overlay_action(scene="winner", cut_armed=False, tech_pause=False) == "now"


def test_bridge_window_follows_phase() -> None:
    assert bridge_window(phase="live", paused=False) is False
    assert bridge_window(phase="freeze", paused=False) is True
    assert bridge_window(phase="live", paused=True) is True


def test_pages_wait_for_a_person() -> None:
    assert page_may_reload(text_focused=True, action_busy=False) is False
    assert page_may_reload(text_focused=False, action_busy=False) is True
    assert watch_may_reload(phase="live", paused=False, media_reconnecting=False) is False
    assert watch_may_reload(phase="live", paused=False, media_reconnecting=True) is True


def test_agent_waits_until_platform_ready() -> None:
    assert agent_may_swap(api_in_manifest=True, api_apply=True, ready_sha=None, manifest_sha="abc") is False
    assert (
        agent_may_swap(api_in_manifest=True, api_apply=True, ready_sha="abc", manifest_sha="abc") is True
    )
    assert agent_may_swap(api_in_manifest=False, api_apply=False, ready_sha=None, manifest_sha="abc") is True


def test_failed_sha_is_not_retried_but_a_wait_is(tmp_path: Path) -> None:
    path = tmp_path / "state.json"
    write_state(path, {"sha": "a", "status": "failed"})
    assert needs_work(read_state(path), "a", "platform") is False
    assert needs_work(read_state(path), "b", "platform") is True
    write_state(path, {"sha": "a", "status": "applied", "overlay": "waiting_scene"})
    assert needs_work(read_state(path), "a", "laptop") is True


def test_lock_is_one_at_a_time(tmp_path: Path) -> None:
    path = tmp_path / "patch.lock"
    assert acquire_lock(path) is True
    assert acquire_lock(path) is False
    release_lock(path)
    assert acquire_lock(path) is True
    release_lock(path)


def test_static_keeps_old_hashed_files_and_writes_shell_last(tmp_path: Path) -> None:
    src = tmp_path / "src"
    (src / "assets").mkdir(parents=True)
    (src / "assets" / "app.abc.js").write_text("new", encoding="utf-8")
    (src / "index.html").write_text("shell", encoding="utf-8")
    (src / "version.json").write_text('{"id":"abc"}', encoding="utf-8")
    dest = tmp_path / "html"
    (dest / "assets").mkdir(parents=True)
    (dest / "assets" / "app.old.js").write_text("old", encoding="utf-8")
    ordered = deploy_tree(src, dest)
    assert ordered[-1] == "version.json"
    assert (dest / "assets" / "app.old.js").read_text(encoding="utf-8") == "old"
    assert (dest / "assets" / "app.abc.js").read_text(encoding="utf-8") == "new"


def test_checksum_rejects_a_short_file(tmp_path: Path) -> None:
    path = tmp_path / "a.bin"
    path.write_bytes(b"hello")
    assert checksum_ok(path, sha256_file(path)) is True
    assert checksum_ok(path, "0" * 64) is False


def test_bridge_copy_skips_state_files() -> None:
    names = bridge_names_to_copy(
        [
            "STK.Bridge.dll",
            "STK.Bridge.deps.json",
            "config.json",
            "sequence.txt",
            "allowlist.json",
            "command-acks.json",
            "notes.txt",
        ]
    )
    assert names == ["STK.Bridge.dll", "STK.Bridge.deps.json"]


def test_bridge_restore_previous_dll_when_health_fails(tmp_path: Path) -> None:
    src = tmp_path / "src"
    dest = tmp_path / "dest"
    src.mkdir()
    dest.mkdir()
    (src / "STK.Bridge.dll").write_bytes(b"new-dll")
    (src / "STK.Bridge.deps.json").write_text("{}", encoding="utf-8")
    (dest / "STK.Bridge.dll").write_bytes(b"old-dll")
    calls: list[str] = []
    during: list[bytes] = []

    result = install_bridge(
        src,
        dest,
        unload=lambda: (calls.append("unload"), during.append((dest / "STK.Bridge.dll").read_bytes())),
        load=lambda: calls.append("load"),
        health=lambda: False,
    )
    assert result == "rolled_back"
    assert (dest / "STK.Bridge.dll").read_bytes() == b"old-dll"
    assert calls[0] == "unload"
    assert during[0] == b"old-dll"


def test_bridge_stays_put_when_unload_does_not_release_it(tmp_path: Path) -> None:
    src = tmp_path / "src"
    dest = tmp_path / "dest"
    src.mkdir()
    dest.mkdir()
    (src / "STK.Bridge.dll").write_bytes(b"new-dll")
    (dest / "STK.Bridge.dll").write_bytes(b"old-dll")
    calls: list[str] = []
    result = install_bridge(
        src,
        dest,
        unload=lambda: calls.append("unload"),
        load=lambda: calls.append("load"),
        health=lambda: True,
    )
    assert result == "still_loaded"
    assert calls == ["unload"]
    assert (dest / "STK.Bridge.dll").read_bytes() == b"old-dll"
    assert not (dest / "STK.Bridge.dll.prev").exists()


class _Ops:
    def __init__(self) -> None:
        self.static = 0
        self.api: list[str] = []
        self.swaps = 0
        self.refresh = 0
        self.bridge = 0
        self.ready = None
        self.scene = "ingame"
        self.cut = False
        self.pause = False
        self.phase = "live"
        self.paused = False

    def deploy_static(self, part):
        self.static += 1
        return True

    def recreate_api(self, image: str) -> bool:
        self.api.append(image)
        return image != "bad"

    def ready_sha(self):
        return self.ready

    def swap_agent(self, part) -> bool:
        self.swaps += 1
        return True

    def overlay_scene(self):
        return self.scene, self.cut, self.pause

    def refresh_overlay(self) -> str:
        self.refresh += 1
        return "now"

    def match_window(self):
        return self.phase, self.paused

    def install_bridge(self, part) -> str:
        self.bridge += 1
        return "done"


def test_platform_skips_schema_and_still_lays_pages() -> None:
    ops = _Ops()
    state = apply_role(
        "platform",
        {"sha": "s1", "static": {"director": True}, "api": {"apply": False, "reason": "schema"}},
        None,
        ops,
    )
    assert ops.static == 1
    assert ops.api == []
    assert state["api"] == "skipped_schema"
    assert state["status"] == "applied"


def test_platform_rollback_is_terminal() -> None:
    ops = _Ops()
    state = apply_role("platform", {"sha": "s1", "api": {"apply": True, "image": "bad"}}, None, ops)
    assert state["status"] == "failed"
    assert needs_work(state, "s1", "platform") is False


def test_laptop_waits_for_api_then_refreshes_off_ingame() -> None:
    ops = _Ops()
    manifest = {"sha": "s1", "api": {"apply": True}, "agent": {"apply": True}, "static": {"overlay": True}}
    waiting = apply_role("laptop", manifest, None, ops)
    assert waiting["agent"] == "waiting_api"
    assert ops.swaps == 0
    ops.ready = "s1"
    ops.scene = "break"
    done = apply_role("laptop", manifest, waiting, ops)
    assert ops.swaps == 1
    assert ops.refresh == 1
    assert done["overlay"] == "done"


def test_game_waits_for_freeze() -> None:
    ops = _Ops()
    manifest = {"sha": "s1", "bridge": {"apply": True}}
    held = apply_role("game", manifest, None, ops)
    assert held["bridge"] == "waiting_phase"
    assert ops.bridge == 0
    ops.phase = "freeze"
    done = apply_role("game", manifest, held, ops)
    assert ops.bridge == 1
    assert done["status"] == "applied"


def test_rcon_packet_contains_command_not_a_log_line() -> None:
    packet = encode_packet(2, 2, "css_plugins unload STK.Bridge")
    assert b"css_plugins unload STK.Bridge" in packet
    assert packet[:4] == (len(packet) - 4).to_bytes(4, "little")


def test_classify_cli() -> None:
    import subprocess

    proc = subprocess.run(
        [sys.executable, "-m", "live_receive", "classify", "apps/overlay/src/App.svelte"],
        cwd=str(ROOT),
        env={**dict(**{k: v for k, v in __import__("os").environ.items()}), "PYTHONPATH": str(ROOT / "tools")},
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0
    body = json.loads(proc.stdout)
    assert body["static"]["watch"] is True


def test_lock_from_a_dead_process_can_be_taken(tmp_path: Path) -> None:
    path = tmp_path / "patch.lock"
    path.write_text("2147483647", encoding="ascii")
    assert acquire_lock(path) is True
    release_lock(path)


def test_zip_cannot_leave_its_folder(tmp_path: Path) -> None:
    import zipfile

    archive = tmp_path / "pack.zip"
    with zipfile.ZipFile(archive, "w") as handle:
        handle.writestr("../escape.txt", "nope")
    with zipfile.ZipFile(archive) as handle:
        try:
            safe_extract(handle, tmp_path / "out")
            raised = False
        except ValueError:
            raised = True
    assert raised is True
    assert not (tmp_path / "escape.txt").exists()


def test_manifest_download_reads_the_file_itself() -> None:
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    from live_receive.__main__ import fetch_manifest_file

    seen: dict[str, str] = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            seen["accept"] = self.headers.get("Accept") or ""
            body = b'{"sha":"abc"}'
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt: str, *args) -> None:
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        data = fetch_manifest_file(f"http://127.0.0.1:{port}/manifest", "token")
    finally:
        server.shutdown()
    assert data["sha"] == "abc"
    assert seen["accept"] == "application/octet-stream"


def test_rcon_refusal_returns_without_waiting_out_the_pause() -> None:
    import socket
    import threading
    import time

    from live_receive.rcon import exec_command

    ready = threading.Event()
    holder: dict[str, int] = {}

    def serve() -> None:
        srv = socket.socket()
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)
        holder["port"] = srv.getsockname()[1]
        ready.set()
        conn, _ = srv.accept()
        conn.settimeout(2)
        conn.recv(4096)
        conn.sendall(encode_packet(-1, 2, ""))
        conn.close()
        srv.close()

    threading.Thread(target=serve, daemon=True).start()
    assert ready.wait(2)
    started = time.monotonic()
    refused = False
    try:
        exec_command("127.0.0.1", holder["port"], "secret", "status", timeout=5)
    except PermissionError:
        refused = True
    assert refused is True
    assert time.monotonic() - started < 3
