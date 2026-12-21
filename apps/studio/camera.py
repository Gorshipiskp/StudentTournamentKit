"""Observer station. No inbound control port, only local CS2 Game State Integration."""

import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import httpx

from .observer_input import ObserverWindow
from .security import HEX_ID

HEADER = "// STK Studio camera\n"
GSI_PORT = 18785
MAX_AGE = 1.5
RESULTS = (
    "sent",
    "confirmed",
    "background",
    "busy",
    "failed",
    "manual",
    "expired",
    "playing",
)


def identity(cue, value):
    return hashlib.sha256(f"{cue}:{value}".encode()).hexdigest()


def write_cfg(path, body):
    if path.is_symlink() or (
        path.exists() and not path.read_text(encoding="utf-8").startswith(HEADER)
    ):
        raise ValueError(f"Файл {path.name} уже занят.")
    tmp = path.with_name(secrets.token_hex(8) + ".tmp")
    with tmp.open("x", encoding="utf-8") as file:
        file.write(HEADER + body)
    tmp.replace(path)


def spectator(cfg, focus):
    target = focus["target"]
    if target == "auto":
        line = "spec_autodirector 1"
    elif type(target) is int and 0 <= target < 64:
        line = f"spec_autodirector 0\nspec_mode 1\nspec_player {target}"
    else:
        raise ValueError("Неверный номер игрока.")
    if not cfg.is_dir():
        raise ValueError("Нужна папка game/csgo/cfg наблюдателя.")
    write_cfg(cfg / "stk_focus.cfg", line + "\n")


def setup(cfg):
    config = cfg / "gamestate_integration_stk_camera.cfg"
    secret = secrets.token_hex(24)
    if config.is_file() and not config.is_symlink():
        old = config.read_text(encoding="utf8")
        saved = re.search(r'"token" "([a-f0-9]{48})"', old)
        if saved:
            secret = saved[1]
    write_cfg(
        config,
        f'''"STK Camera"
{{
    "uri" "http://127.0.0.1:{GSI_PORT}/observer"
    "timeout" "2.0"
    "buffer" "0.05"
    "throttle" "0.10"
    "heartbeat" "1.0"
    "auth" {{ "token" "{secret}" }}
    "data" {{ "provider" "1" "map" "1" "player_id" "1" }}
}}
''',
    )
    write_cfg(cfg / "stk_camera.cfg", 'bind "F8" "exec stk_focus"\n')
    spectator(cfg, {"target": "auto"})
    return secret


class Telemetry(BaseHTTPRequestHandler):
    timeout = 2

    def log_message(self, *args):
        pass

    def do_POST(self):
        received = time.perf_counter()
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if (
                self.path != "/observer"
                or not 1 <= n <= 65536
                or "Transfer-Encoding" in self.headers
            ):
                return self.send_error(400)
            packet = json.loads(self.rfile.read(n))
            token = packet["auth"]["token"]
            if not isinstance(token, str) or not hmac.compare_digest(
                token, self.server.secret
            ):
                return self.send_error(403)
            player = packet.get("player") or {}
            provider = packet["provider"]
            if str(provider["appid"]) != "730":
                return self.send_error(400)
            steam = str(player.get("steamid", ""))
            playing = (
                steam not in ("", "0")
                and steam == str(provider.get("steamid"))
                and player.get("team") in ("CT", "T")
            )
            self.server.sample = (
                received,
                str(player.get("name", "")),
                steam,
                playing,
            )
        except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
            return self.send_error(400)
        self.send_response(200)
        self.send_header("Content-Length", "0")
        self.end_headers()


class Station:
    def __init__(self, cfg, window=None, receiver=None):
        self.cfg, self.window, self.receiver = cfg, window, receiver
        self.last = self.status = self.expected = ""
        self.before = None
        self.player_field = 2
        self.when = 0

    def recent(self):
        sample = self.receiver.sample if self.receiver else None
        return sample if sample and time.perf_counter() - sample[0] < 4 else None

    def report(self):
        sample = self.recent()
        if (
            self.status == "sent"
            and self.expected
            and sample
            and sample is not self.before
            and self.when < sample[0] <= self.when + 4
            and not sample[3]
            and sample[self.player_field]
            and identity(self.last, sample[self.player_field]) == self.expected
        ):
            self.status = "confirmed"
            print("CS2 подтвердил игрока.", flush=True)
        return {
            "automatic": bool(self.window),
            "telemetry": bool(sample),
            "cue": self.last,
            "result": self.status,
        }

    def receive(self, focus, started):
        if not focus or focus["id"] == self.last:
            return
        if not HEX_ID.fullmatch(focus["id"]):
            raise ValueError("Неверный номер команды.")
        self.last, self.expected = focus["id"], focus.get("expected", "")
        self.player_field = 1 if focus.get("bot") else 2
        self.status = "expired"
        budget = min(MAX_AGE, float(focus.get("ttl", 0)))
        if not 0 < budget or time.monotonic() - started >= budget:
            return
        sample = self.recent()
        if self.window and sample and sample[3]:
            self.status = "playing"
            return
        try:
            spectator(self.cfg, focus)
            if time.monotonic() - started >= budget:
                return
            self.status = self.window.apply() if self.window else "manual"
            self.when = time.perf_counter()
            self.before = self.recent()
        except (ValueError, OSError):
            self.status = "failed"
        print(
            {
                "background": "Переключитесь в окно клиента CS2 и повторите выбор.",
                "sent": "Команда отправлена в CS2.",
                "manual": "Команда готова. В CS2 нажмите клавишу для exec stk_focus.",
                "busy": "Отпустите клавиши и повторите выбор.",
                "failed": "Проверьте папку клиента и доступ Windows.",
            }.get(self.status, "Проверьте камеру."),
            flush=True,
        )


def listen(station, call, api, match, session):
    while True:
        started = time.monotonic()
        try:
            plan = call(
                api, {"match": match, "session": session, "camera": station.report()}
            )
            station.receive(plan.get("focus"), started)
        except (httpx.HTTPError, OSError) as exc:
            print("Повтор подключения", type(exc).__name__, flush=True)
            time.sleep(1)
        time.sleep(0.09)


def find_client(steam):
    paths = [steam]
    libraries = steam / "steamapps/libraryfolders.vdf"
    if libraries.is_file():
        for path in re.findall(
            r'"path"\s+"([^"]+)"', libraries.read_text(encoding="utf-8")
        ):
            root = Path(path.replace("\\\\", "\\"))
            if root.is_absolute() and not str(root).startswith("\\\\"):
                paths.append(root)
    for path in paths:
        game = path / "steamapps/common/Counter-Strike Global Offensive/game"
        if (game / "csgo/cfg").is_dir() and (game / "bin/win64/cs2.exe").is_file():
            return game / "csgo/cfg"
    return None


def choose_config():
    if os.getenv("STUDIO_CAMERA_CFG"):
        return Path(os.environ["STUDIO_CAMERA_CFG"])
    candidate = None
    if os.name == "nt":
        import winreg

        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam"
            ) as key:
                steam = Path(winreg.QueryValueEx(key, "SteamPath")[0])
                candidate = find_client(steam)
        except (OSError, UnicodeError):
            pass
    suggestion = f" [Enter — {candidate}]" if candidate else ""
    entered = (
        input("Папка game/csgo/cfg клиента CS2" + suggestion + " > ").strip().strip('"')
    )
    return Path(entered or candidate or ".")


def run(call, api, match):
    session = secrets.token_hex(8)
    call(api, {"match": match, "session": session, "check": True})
    cfg = choose_config()
    if not cfg.is_dir() or tuple(s.lower() for s in cfg.resolve().parts[-3:]) != (
        "game",
        "csgo",
        "cfg",
    ):
        raise SystemExit("Укажите папку game/csgo/cfg клиента CS2.")
    if (cfg.resolve().parents[2] / "steamcmd.exe").exists():
        raise SystemExit("Здесь установлен выделенный сервер. Нужна папка клиента CS2.")
    print(
        "Только для ПК наблюдателя. Автоматический режим использует F8 и создаёт файлы камеры и обратной связи в cfg."
    )
    mode = input("1 — переключать с пульта автоматически, Enter — вручную > ").strip()
    if not mode:
        return listen(Station(cfg), call, api, match, session)
    if mode != "1":
        raise SystemExit("Выберите режим управления.")
    try:
        window = ObserverWindow(cfg)
        with HTTPServer(("127.0.0.1", GSI_PORT), Telemetry) as server:
            server.secret = setup(cfg)
            server.sample = None
            threading.Thread(target=server.serve_forever, daemon=True).start()
            print("В консоли наблюдателя выполните один раз: exec stk_camera")
            print(
                "F8 будет назначена на exec stk_focus. Закройте консоль, оставьте CS2 активной."
            )
            print(
                "Если клиент уже открыт, для обратной связи перезапустите его перед эфиром."
            )
            try:
                listen(Station(cfg, window, server), call, api, match, session)
            finally:
                server.shutdown()
    except (ValueError, OSError) as exc:
        raise SystemExit(f"Проверьте папку клиента и порт {GSI_PORT}. {exc}")
