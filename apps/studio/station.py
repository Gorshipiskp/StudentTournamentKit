"""Outbound-only Windows dedicated server agent, archive sender and spectator cue file."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import queue
import runpy
import secrets
import socket
import subprocess
import threading
import time
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import httpx

from . import camera
from .bridge import signature
from .network import invitation
from .practice import COMMANDS
from .security import HEX_ID, MAX_DEMO

ROOT = Path(__file__).resolve().parents[2]
LOCAL_MATCH = "fa12300000000001"


class Inlet(BaseHTTPRequestHandler):
    timeout = 3

    def log_message(self, *args):
        pass

    def do_POST(self):
        try:
            n = int(self.headers.get("content-length", "0"))
            if self.path != "/api/v1/internal/cs2/events" or not 1 <= n <= 65536:
                return self.send_error(400)
            raw = self.rfile.read(n)
            if not hmac.compare_digest(
                self.headers.get("X-STK-Signature", ""),
                signature(self.server.secret, raw),
            ):
                return self.send_error(401)
            event = json.loads(raw)
            if event["match_id"] != LOCAL_MATCH or event["server_id"] != "local_lab":
                return self.send_error(403)
            self.server.events.put_nowait(event)
        except (ValueError, TypeError, KeyError, queue.Full):
            return self.send_error(400)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"{}")


def command(cmd, secret):
    if cmd.get("type") not in COMMANDS.values() or not HEX_ID.fullmatch(cmd["id"]):
        raise ValueError("Команда не входит в набор репетиции.")
    body = json.dumps(
        {
            "type": cmd["type"],
            "command_id": cmd["id"],
            "match_id": LOCAL_MATCH,
            "server_id": "local_lab",
            "timestamp": datetime.now(UTC).isoformat(timespec="milliseconds"),
            "payload": {},
        }
    ).encode()
    response = (
        httpx.post(
            "http://127.0.0.1:27199/v1/commands",
            content=body,
            headers={
                "X-STK-Signature": signature(secret, body),
                "Content-Type": "application/json",
            },
            timeout=5,
            trust_env=False,
        )
        .raise_for_status()
        .json()
    )
    return {
        "id": cmd["id"],
        "ok": response.get("command_id") == cmd["id"]
        and response.get("status") in ("confirmed", "duplicate"),
    }


def upload(api, folder, match, key):
    if not HEX_ID.fullmatch(key):
        raise ValueError("Неизвестный номер записи.")
    file = folder / f"studio_{key}.dem"
    if file.is_symlink() or file.resolve().parent != folder.resolve():
        raise ValueError("Проверьте папку CS2.")
    stat = file.stat()
    if not 1024 <= stat.st_size <= MAX_DEMO:
        return False
    time.sleep(2)
    if (
        file.stat().st_mtime_ns != stat.st_mtime_ns
        or file.stat().st_size != stat.st_size
    ):
        return False
    with file.open("rb") as f:
        if f.read(8) != b"PBDEMS2\0":
            return False
        f.seek(0)
        checksum = hashlib.file_digest(f, "sha256").hexdigest()
        f.seek(0)
        response = api.post(
            f"demo/{match}",
            files={"file": (file.name, f)},
            headers={"X-STK-Sha256": checksum},
            timeout=240,
        )
        response.raise_for_status()
        if response.json()["sha256"] != checksum:
            raise ValueError("Ошибка проверки архива.")
    print("Демо сохранено и сверено", file.name, stat.st_size, flush=True)
    return True


def call(api, data):
    r = api.post("station", json=data)
    if r.status_code in (401, 403, 409):
        raise SystemExit(
            "Studio отклонила подключение. Проверьте приглашение и текущую карту."
        )
    return r.raise_for_status().json()


def archive(match, api, folder):
    while True:
        try:
            data = call(api, {"match": match})
            if data.get("upload"):
                upload(api, folder, match, data["upload"])
        except (httpx.HTTPError, OSError) as exc:
            print("Повтор подключения", type(exc).__name__, flush=True)
            time.sleep(3)
        time.sleep(1)


def launch(root, secret):
    exe = root / "game/bin/win64/cs2.exe"
    plugin = (
        root / "game/csgo/addons/counterstrikesharp/plugins/STK.Bridge/STK.Bridge.dll"
    )
    if (
        not exe.is_file()
        or not (root / "steamcmd.exe").is_file()
        or not plugin.is_file()
        or "STK_BOT_TEST".encode("utf-16le") not in plugin.read_bytes()
    ):
        raise SystemExit(
            "Укажите папку выделенного сервера со SteamCMD и STK.Bridge 0.5.1+."
        )
    running = subprocess.run(
        ["tasklist.exe", "/fi", "imagename eq cs2.exe", "/fo", "csv", "/nh"],
        capture_output=True,
        check=True,
    )
    if b"cs2.exe" in running.stdout.lower():
        raise SystemExit(
            "Сначала запустите станцию, затем подключите наблюдателя. CS2 уже работает."
        )
    with (
        socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as game,
        socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as tv,
        socket.socket() as cmd,
    ):
        game.bind(("0.0.0.0", 27155))
        tv.bind(("0.0.0.0", 27156))
        cmd.bind(("127.0.0.1", 27199))
    host = os.environ.get("STUDIO_TV_HOST", "127.0.0.1")
    if host != "127.0.0.1":
        from .network import private_ipv4

        host = private_ipv4(host)
    password = secrets.token_hex(10)
    args = [
        str(exe),
        "-dedicated",
        "-console",
        "-insecure",
        "-ip",
        host,
        "-port",
        "27155",
        "+sv_lan",
        "1",
        "+sv_password",
        secrets.token_hex(18),
        "+tv_enable",
        "1",
        "+tv_port",
        "27156",
        "+tv_password",
        password,
        "+tv_delay",
        "0",
        "+tv_autorecord",
        "0",
        "+game_type",
        "0",
        "+game_mode",
        "0",
        "+map",
        "de_dust2",
        "+sv_hibernate_when_empty",
        "0",
        "+bot_quota_mode",
        "normal",
        "+bot_join_after_player",
        "0",
        "+bot_stop",
        "0",
        "+bot_quota",
        "10",
        "+mp_warmuptime",
        "3600",
        "+mp_warmup_pausetimer",
        "1",
    ]
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = subprocess.SW_HIDE
    proc = subprocess.Popen(
        args,
        cwd=exe.parent,
        startupinfo=startup,
        creationflags=subprocess.CREATE_NEW_CONSOLE,
        env=dict(
            {k: v for k, v in os.environ.items() if not k.startswith("STUDIO_")},
            STK_BOT_TEST="1",
            STK_BOT_SECRET=secret,
        ),
    )
    print("Выделенный сервер запущен. Для наблюдателя", host + ":27156", flush=True)
    if os.isatty(1):
        print("Одноразовый пароль GOTV", password, flush=True)
    return proc


def run(root, api, match, line):
    payload = {"match": match, "session": secrets.token_hex(8)}
    plan = call(api, payload)
    if plan["stop"] or plan.get("busy"):
        raise SystemExit("Создайте новую репетицию.")
    with HTTPServer(("127.0.0.1", 18787), Inlet) as inlet:
        inlet.events = queue.Queue(maxsize=64)
        inlet.secret = secrets.token_urlsafe(34)
        proc = launch(root, inlet.secret)
        threading.Thread(target=inlet.serve_forever, daemon=True).start()
        warm = False
        started = False
        last = time.monotonic()
        launch_at = last
        active = False
        awaiting = None
        pending = []
        retry = 0
        try:
            while proc.poll() is None:
                while len(pending) < 6 and not inlet.events.empty():
                    e = inlet.events.get_nowait()
                    p = e["payload"]
                    if (
                        e["type"] == "heartbeat"
                        and len(p.get("players", [])) == 10
                        and not warm
                    ):
                        for cmd in (
                            "mp_warmuptime 3600",
                            "mp_warmup_pausetimer 1",
                            "mp_freezetime 6",
                            "mp_roundtime_defuse 1",
                        ):
                            line(proc.pid, cmd)
                            time.sleep(0.15)
                        warm = True
                        print(
                            "Составы на сервере. Нажмите «Начать игру» в Studio.",
                            flush=True,
                        )
                    if e["type"] == "round_end":
                        print("Раунд", p.get("score"), flush=True)
                    pending.append(e)
                if not warm and time.monotonic() - launch_at > 170:
                    raise SystemExit(
                        "Нет двух составов. Проверьте журнал CounterStrikeSharp."
                    )
                try:
                    plan = call(api, {**payload, "events": pending, "ack": awaiting})
                    pending = []
                    awaiting = None
                    last = time.monotonic()
                    if plan["stop"]:
                        break
                    if plan["command"]:
                        cmd = plan["command"]
                        awaiting = command(cmd, inlet.secret)
                        print(cmd["type"], awaiting["ok"], flush=True)
                        if awaiting["ok"] and cmd["type"] in ("StartDemo", "StopDemo"):
                            active = cmd["type"] == "StartDemo"
                    if plan["playing"] and warm and not started:
                        line(proc.pid, "mp_warmup_pausetimer 0")
                        time.sleep(0.25)
                        line(proc.pid, "mp_warmup_end")
                        started = True
                        print("Игра началась", flush=True)
                    if plan["upload"] and time.monotonic() >= retry:
                        retry = time.monotonic() + 7
                        try:
                            if not upload(
                                api, root / "game/csgo", match, plan["upload"]
                            ):
                                print("Ожидание файла GOTV", flush=True)
                        except (OSError, httpx.HTTPError):
                            print(
                                "Архив не подтверждён, повтор через 7 секунд",
                                flush=True,
                            )
                            call(api, {**payload, "issue": True})
                except (httpx.HTTPError, OSError):
                    if time.monotonic() - last > 90:
                        raise SystemExit("Потеряна связь со Studio.")
                    time.sleep(1)
                time.sleep(0.45)
        finally:
            inlet.shutdown()
            if proc.poll() is None:
                if active:
                    line(proc.pid, "tv_stoprecord")
                    time.sleep(4)
                line(proc.pid, "quit")
                try:
                    proc.wait(30)
                except subprocess.TimeoutExpired:
                    proc.terminate()
                    proc.wait()
            print(f"Выход сервера · 0x{proc.returncode:08X}", flush=True)
            try:
                call(api, {**payload, "exit": proc.returncode})
            except (httpx.HTTPError, SystemExit):
                pass
    return proc.returncode


def _send(pid, cmd):
    win = runpy.run_path(str(ROOT / "infra/game-server/stk-bots.py"))
    win["console_line"](pid, cmd)


def send(pid, cmd):
    import multiprocessing

    task = multiprocessing.Process(target=_send, args=(pid, cmd))
    task.start()
    task.join(6)
    if task.exitcode != 0:
        print("Консоль сервера не ответила.", flush=True)


def main():
    role, match, api = invitation(("server", "camera", "archive"))
    with api:
        if role == "camera":
            camera.run(call, api, match)
        else:
            root = Path(
                os.environ.get("STUDIO_SERVER_ROOT")
                or input("Папка сервера [Z:\\cs2_dedicated_server] > ")
                .strip()
                .strip('"')
                or "Z:/cs2_dedicated_server"
            )
            if role == "archive":
                archive(match, api, root / "game/csgo")
            else:
                return int(run(root, api, match, send) != 0)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("Остановлено.")
