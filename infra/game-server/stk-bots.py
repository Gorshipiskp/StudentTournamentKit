"""One local round on the Windows dedicated server. Requires STK.Bridge 0.5.1+."""

import ctypes
import hmac
import json
import multiprocessing
import os
import secrets
import socket
import subprocess
import sys
import time
from ctypes import wintypes as w
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path


def console_line(pid, command):
    # A separate helper attaches only to the hidden dedicated console.
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.FreeConsole()
    if not kernel.AttachConsole(pid):
        return
    kernel.CreateFileW.restype = w.HANDLE
    handle = kernel.CreateFileW("CONIN$", 0xC0000000, 3, None, 3, 0, None)

    class Key(ctypes.Structure):
        _fields_ = [
            ("type", w.WORD), ("down", w.BOOL), ("repeat", w.WORD),
            ("vk", w.WORD), ("scan", w.WORD), ("char", w.WCHAR), ("state", w.DWORD),
        ]

    keys = [Key(1, down, 1, ord(c.upper()), 0, c, 0) for c in command + "\r" for down in (1, 0)]
    count = w.DWORD()
    try:
        kernel.WriteConsoleInputW(w.HANDLE(handle), (Key * len(keys))(*keys), len(keys), ctypes.byref(count))
    finally:
        kernel.CloseHandle(w.HANDLE(handle))
        kernel.FreeConsole()


def send_line(proc, command):
    if proc.poll() is not None:
        return
    helper = multiprocessing.Process(target=console_line, args=(proc.pid, command))
    helper.start()
    helper.join(5)


class Receiver(BaseHTTPRequestHandler):
    timeout = 2

    def log_message(self, *args):
        pass

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 65536 or self.path != "/api/v1/internal/cs2/events":
                return self.send_error(400)
            body = self.rfile.read(length)
            tag = "sha256=" + hmac.digest(self.server.secret.encode(), body, "sha256").hex()
            if not hmac.compare_digest(self.headers.get("X-STK-Signature", ""), tag):
                return self.send_error(401)
            event = json.loads(body)
            if event["server_id"] != "local_lab" or event["match_id"] != "fa12300000000001":
                return self.send_error(409)
            self.server.observe(event)
        except (ValueError, KeyError, TypeError):
            return self.send_error(400)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"{}")


class Practice(HTTPServer):
    allow_reuse_address = False
    timeout = 0.5
    done = False
    ready = False
    fight = False
    last = None

    def observe(self, event):
        p = event["payload"]
        rows = p.get("players") or []
        if event["type"] == "heartbeat" and p.get("map") == "de_dust2":
            bots = [r for r in rows if r.get("is_bot") and r.get("details")]
            sides = [sum(r["side"] == side for r in bots) for side in ("team_a", "team_b")]
            if not self.ready and sides == [5, 5]:
                self.ready = True
                print(f"STK.Bridge {p['bridge_version']} · Dust II · 5 на 5 · подпись проверена")
            phase = p["phase"]
            alive = sum(r["alive"] for r in bots)
            if self.ready and phase == "live" and alive < 10 and sides == [5, 5]:
                self.fight = True
            if (phase, alive) != self.last:
                label = {"warmup": "Разминка", "freeze": "Закупка", "live": "Игра"}.get(phase, phase)
                if phase != "warmup" or not self.last:
                    print(f"{label} · в живых {alive} из 10")
                self.last = (phase, alive)
        if event["type"] == "round_end" and p.get("winner") in ("team_a", "team_b"):
            score = p["score"]
            print(f"Раунд завершён · CT {score['team_a']} — {score['team_b']} T")
            self.done = self.ready and self.fight


def main():
    root = Path(__file__).resolve().parent
    exe = root / "game/bin/win64/cs2.exe"
    plugin = root / "game/csgo/addons/counterstrikesharp/plugins/STK.Bridge/STK.Bridge.dll"
    if not exe.is_file() or not plugin.is_file() or not (root / "steamcmd.exe").exists():
        raise SystemExit("Положите скрипт рядом со steamcmd.exe на выделенном сервере с STK.Bridge.")
    if "STK_BOT_TEST".encode("utf-16le") not in plugin.read_bytes():
        raise SystemExit("Обновите STK.Bridge до 0.5.1 или новее.")
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp, socket.socket() as tcp:
        udp.bind(("0.0.0.0", 27155))
        tcp.bind(("127.0.0.1", 27199))
    with Practice(("127.0.0.1", 18787), Receiver) as server:
        server.secret = secrets.token_urlsafe(32)
        args = [
            str(exe), "-dedicated", "-console", "-insecure", "-nohltv",
            "-ip", "127.0.0.1", "-port", "27155", "+sv_lan", "1",
            "+sv_password", secrets.token_hex(16), "+game_type", "0", "+game_mode", "0",
            "+map", "de_dust2", "+sv_hibernate_when_empty", "0", "+bot_quota_mode", "normal",
            "+bot_join_after_player", "0", "+bot_stop", "0", "+bot_quota", "10",
            "+mp_do_warmup_period", "0", "+mp_freezetime", "4", "+mp_roundtime_defuse", "1",
            "+mp_warmup_end",
        ]
        startup = subprocess.STARTUPINFO()
        startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startup.wShowWindow = subprocess.SW_HIDE
        print("Запускаю выделенный сервер. Один раунд с ботами, до 8 минут. Ctrl+C для остановки.")
        proc = subprocess.Popen(
            args, cwd=exe.parent, creationflags=subprocess.CREATE_NEW_CONSOLE, startupinfo=startup,
            env=dict(os.environ, STK_BOT_TEST="1", STK_BOT_SECRET=server.secret),
        )
        try:
            deadline = time.monotonic() + 480
            warmup_retry = 0
            while proc.poll() is None and not server.done and time.monotonic() < deadline:
                server.handle_request()
                if server.ready and server.last[0] == "warmup" and time.monotonic() >= warmup_retry:
                    # CS2 can re-apply map defaults after command-line +cvars.
                    if not warmup_retry:
                        send_line(proc, "mp_freezetime 6")
                        send_line(proc, "mp_roundtime_defuse 1")
                    send_line(proc, "mp_warmup_end")
                    warmup_retry = time.monotonic() + 12
        except KeyboardInterrupt:
            print("Проверка прервана.")
        finally:
            if proc.poll() is None:
                print("Останавливаю выделенный сервер…")
                send_line(proc, "quit")
                try:
                    proc.wait(30)
                except subprocess.TimeoutExpired:
                    proc.terminate()
                    proc.wait()
        print("Раунд и данные плагина проверены." if server.done else "Проверка раунда не завершена.")
        if proc.returncode:
            print(f"Ошибка при завершении сервера · 0x{proc.returncode:08X}")
        return int(not server.done or proc.returncode != 0)


if __name__ == "__main__":
    sys.exit(main())
