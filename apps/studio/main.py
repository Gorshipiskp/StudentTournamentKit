"""One origin for the control room, invitations and OBS browser source."""

import base64
import hashlib
import hmac
import json
import os
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import bridge, practice, rules, security
from .rules import Conflict, current, need, uid
from .store import Store, active

HERE = Path(__file__).parent
RIGHTS = {
    "judge": {"review", "cancel", "resume", "forfeit", "pause"},
    "server": set(),
    "archive": set(),
    "camera": set(),
    "operator": {"mark", "focus"},
    "director": {
        "mark",
        "replay",
        "focus",
        "scene",
        "delay",
        "check",
        "duel_point",
        "ban",
        "duel",
    },
    "overlay": set(),
    "watch": set(),
    "agent": set(),
    "publish": set(),
}


def config(key):
    return os.getenv("STUDIO_" + key, "").strip()


def cup_state(t, m):
    if t["champion"] is not None:
        return "done"
    if t.get("shutdown") or t.get("server_exit") is not None:
        return "stopped"
    if not m:
        return "draft"
    if m["status"] == "done":
        return "next"
    if m.get("closing"):
        return "archive"
    if m["paused"]:
        return "paused"
    if m["review"] == "requested":
        return "review"
    return m["status"]


def summary(t):
    m = current(t)
    return {
        "practice": bool(t.get("practice")),
        "created": t["created"],
        "state": cup_state(t, m),
        "pair": [t["teams"][i]["name"] for i in m["teams"]] if m else [],
        "teams": [x["name"] for x in t["teams"] if x],
        "registered": sum(bool(x) for x in t["teams"]),
        "total": len(t["teams"]),
        "winner": t["teams"][t["champion"]]["name"]
        if t["champion"] is not None
        else "",
        "current": t["current"] + 1,
        **{k: t[k] for k in ("name", "live", "id", "champion", "size", "format")},
    }


def project(t, role):
    m = current(t)
    if "focus" in t:
        if role not in ("director", "operator", "owner") or t["focus"].get(
            "match"
        ) != active(t):
            t.pop("focus")
        else:
            t["focus"].pop("expected", None)
    if m:
        m["blocks"] = rules.ready(t, m)
        m["veto"] = rules.ban_due(m) if m["status"] == "duel" else False
        m["chooser"] = rules.duel_winner(m) if m["veto"] else None
        for n in m["teams"]:
            for player in t["teams"][n]["players"]:
                player["now"] = m["roster"].get(player["steam"])
    for game in t["matches"]:
        game.pop("roster", None)
        game.pop("bots", None)
        if role != "owner":
            game.pop("demo", None)
            game.pop("record_id", None)
            if role not in ("director", "operator") or game is not m:
                game.pop("marks", None)
            for r in game["maps"]:
                r.pop("marks", None)
            if role in ("overlay", "watch"):
                for key in (
                    "pending",
                    "notice",
                    "error",
                    "observed",
                    "recording",
                    "blocks",
                ):
                    game.pop(key, None)
            for record in game["maps"]:
                record.pop("demo", None)
    if role != "owner":
        t.pop("staff", None)
        if role in ("overlay", "watch", "judge"):
            t.pop("obs", None)
            t.pop("ready", None)
        for group in t["teams"]:
            if group:
                for player in group["players"]:
                    player.pop("steam", None)
    return t


def create_app(folder=None, db_url=None, owner=None, workers=True):
    folder = Path(folder or config("DATA") or HERE / "data")
    folder.mkdir(exist_ok=True, parents=True)
    db = Store(
        db_url
        or config("DATABASE_URL")
        or "sqlite:///" + (folder / "studio.sqlite3").as_posix()
    )
    owner = config("PASSWORD") if owner is None else owner
    if owner and len(owner) < 16:
        raise ValueError("STUDIO_PASSWORD должен содержать минимум 16 символов.")
    url = config("BRIDGE_URL")
    secret = config("BRIDGE_SECRET")
    live = bool(owner and url and len(secret) >= 24 and config("SERVER_ID"))
    if not owner and any(t["live"] and not t.get("practice") for t in db.all()):
        raise ValueError("Для доступа к сохранённым турнирам задайте STUDIO_PASSWORD.")
    attempts = security.LoginAttempts()
    stations = practice.Stations()
    previews = {}
    media_url = config("WHEP_URL")
    if media_url and (
        urlsplit(media_url).scheme != "https"
        or not urlsplit(media_url).hostname
        or "{match}" not in media_url
    ):
        raise ValueError("STUDIO_WHEP_URL должен содержать HTTPS и {match}.")
    if url and (
        urlsplit(url).scheme not in ("http", "https")
        or not urlsplit(url).hostname
        or urlsplit(url).username
    ):
        raise ValueError("Проверьте STUDIO_BRIDGE_URL.")

    @asynccontextmanager
    async def life(_):
        stop = threading.Event()
        if live and workers:
            task = threading.Thread(
                target=bridge.worker, args=(db, url, secret, stop), daemon=True
            )
            task.start()
        yield
        stop.set()
        if live and workers:
            task.join(5)
        db.db.dispose()

    app = FastAPI(lifespan=life, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.store = db
    hosts = ["localhost", "127.0.0.1", "[::1]"]
    if owner:
        hosts += [
            h.strip() for h in config("HOSTS").split(",") if h.strip() and "*" not in h
        ]
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts)

    @app.middleware("http")
    async def privacy(req: Request, call):
        if not owner and req.client.host not in ("127.0.0.1", "::1"):
            return JSONResponse(
                {"detail": "Настройте пароль для сетевого доступа."}, 403
            )
        if req.method == "POST" and req.headers.get(
            "sec-fetch-site", "same-origin"
        ) not in ("same-origin", "none"):
            return JSONResponse({"detail": "Откройте пульт напрямую."}, 403)
        if req.method == "POST":
            if not security.permitted_size(req):
                return JSONResponse(
                    {"detail": "Проверьте размер запроса и Content-Length."}, 413
                )
            if "/demo/" in req.url.path or req.url.path == "/badges":
                try:
                    parts = req.url.path.split("/")
                    await run_in_threadpool(
                        auth,
                        req,
                        parts[2] if len(parts) == 5 else "",
                        ["server", "archive"] if len(parts) == 5 else [],
                    )
                except PermissionError:
                    return JSONResponse({"detail": "Войдите как организатор."}, 401)
        res = await call(req)
        res.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        res.headers["Referrer-Policy"] = "no-referrer"
        res.headers["X-Content-Type-Options"] = "nosniff"
        res.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; connect-src 'self' https:; media-src 'self' blob:; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'self'"
        )
        res.headers["Cache-Control"] = (
            "public, max-age=86400"
            if req.url.path.startswith(("/badges/", "/assets/"))
            and res.status_code == 200
            else "no-store"
        )
        return res

    @app.exception_handler(Conflict)
    async def conflict(_, exc):
        return JSONResponse({"detail": str(exc)}, 409)

    @app.exception_handler(PermissionError)
    async def denied(_, _exc):
        return JSONResponse(
            {"detail": "Войдите снова или получите новую ссылку на матч."}, 401
        )

    def auth(req, cup="", roles=None):
        token = req.headers.get("authorization", "").removeprefix("Bearer ")
        if not token and not owner:
            user = {"role": "owner"}
        else:
            user = db.permission(token)
        role = user["role"]
        if role != "owner":
            if roles is not None and role not in roles:
                raise PermissionError
            if user["cup"] != cup:
                raise PermissionError
        return role, token

    @app.get("/health")
    def health():
        with db.db.connect() as c:
            c.exec_driver_sql("SELECT 1")
        return {"ok": True}

    @app.post("/session")
    def login(req: Request, data: dict):
        valid = bool(owner) and hmac.compare_digest(
            str(data.get("password", "")).encode(), owner.encode()
        )
        if not attempts.allow(req.client.host, valid):
            raise HTTPException(429, "Слишком много попыток. Подождите минуту.")
        if not valid:
            raise HTTPException(401, "Проверьте пароль организатора.")
        return {"token": db.issue("owner")}

    @app.post("/logout")
    def logout(req: Request):
        _, token = auth(req, roles=[])
        db.logout(token)
        return {"ok": True}

    @app.get("/cups")
    def listing(req: Request):
        auth(req, roles=[])
        return {
            "cups": [summary(t) for t in db.all()],
            "live": live,
            "local": not owner,
        }

    @app.post("/cups")
    def create(req: Request, data: dict):
        auth(req, roles=[])
        if data.get("practice") is True:
            t = practice.new()
            db.create(t)
            return summary(t)
        demo = data.get("demo") is True
        real = data.get("live") is True
        need(
            not real or (live and not demo),
            "Подключите игровой сервер и задайте пароль.",
        )
        try:
            t = (
                rules.create("Winter Open", 4, 5, demo=True)
                if demo
                else rules.create(
                    data["name"],
                    int(data["count"]),
                    int(data["size"]),
                    real,
                    data["format"],
                )
            )
        except (KeyError, ValueError, TypeError):
            raise Conflict("Проверьте параметры турнира.")
        db.create(t)
        return summary(t)

    @app.get("/cups/{cup}")
    def view(cup: str, req: Request, since: int = -1):
        role, token = auth(
            req, cup, ["judge", "director", "operator", "overlay", "watch"]
        )
        t = db.get(cup)
        if role != "owner" and db.permission(token)["match"] != active(t):
            raise PermissionError
        presence = (
            stations.report(active(t), role, req.client.host) if active(t) else {}
        )
        camera = (
            {"camera": stations.camera(active(t))}
            if role in ("owner", "director", "operator") and t["live"]
            else {}
        )
        if since == t["rev"]:
            return {
                "now": time.time(),
                **camera,
                **({"stations": presence} if role == "owner" and t["live"] else {}),
            }
        if (
            role in ("owner", "director", "operator")
            and t.get("obs")
            and time.time() - t["obs"].get("at", 0) < 5
        ):
            image = previews.get(active(t))
            if image and image[0] == t["obs"]["at"]:
                t["obs"]["preview"] = image[1]
        return {
            "cup": project(t, role),
            **camera,
            "stations": presence if role == "owner" else None,
            "role": role,
            "now": time.time(),
            "log": db.journal(cup, 30) if role in ("owner", "director") else [],
            "media": media_url.replace("{match}", active(t) or "")
            if role in ("watch", "owner")
            else "",
        }

    @app.post("/cups/{cup}/action")
    def change(cup: str, req: Request, data: dict):
        role, token = auth(req, cup)
        tournament = db.get(cup)
        if not live and tournament["live"] and not tournament.get("practice"):
            raise Conflict("Восстановите настройки игрового сервера.")
        action = data.get("action")
        if not isinstance(action, str) or (
            role != "owner" and action not in RIGHTS[role]
        ):
            raise PermissionError
        need(
            isinstance(data.get("key"), str) and 8 <= len(data["key"]) <= 64,
            "Не указан номер операции.",
        )
        need(type(data.get("version")) is int, "Обновите страницу.")
        if action == "team" and data.get("badge"):
            key = data["badge"]
            need(
                isinstance(key, str)
                and len(key) == 64
                and all(c in "0123456789abcdef" for c in key)
                and (folder / (key + ".png")).is_file(),
                "Загрузите логотип ещё раз.",
            )
        try:
            applied = db.change(
                cup,
                lambda t: rules.execute(t, action, data),
                key=role + ":" + data["key"],
                version=data["version"],
                who=role,
                grant=token if role != "owner" else None,
                # Broadcast cues must not invalidate a judge's pending action.
                bump_version=action not in ("focus", "mark", "replay"),
            )
        except (TypeError, KeyError, IndexError, ValueError, AttributeError):
            raise Conflict("Проверьте введённые данные.")
        return {"applied": applied}

    @app.post("/cups/{cup}/links")
    def access(cup: str, req: Request, data: dict):
        auth(req, roles=[])
        role = data.get("role")
        need(isinstance(role, str) and role in RIGHTS, "Выберите роль.")
        target = db.get(cup)
        if role == "server":
            need(target.get("practice"), "Роль доступна только для репетиции.")
        if role == "archive":
            need(target["live"] and not target.get("practice"), "Доступно для турнира.")
        match = active(target)
        need(match and data.get("match") == match, "Проверьте текущий матч.")
        if data.get("revoke"):
            db.revoke(cup, role, match)
            return {"revoked": True}
        hours = data.get("hours", 12)
        need(
            type(hours) is int and hours in security.LINK_HOURS,
            "Выберите время доступа.",
        )
        return {
            "token": db.issue(role, cup, match, hours),
            "hours": hours,
            "fingerprint": getattr(app.state, "cert_digest", ""),
        }

    @app.get("/cups/{cup}/links")
    def link_status(cup: str, req: Request):
        auth(req, roles=[])
        return {"counts": db.count_links(cup, active(db.get(cup))), "local": not owner}

    @app.post("/badges")
    def save_badge(req: Request, file: UploadFile):
        auth(req, roles=[])
        raw = file.file.read(131073)
        security.validate_png(raw)
        key = hashlib.sha256(raw).hexdigest()
        dest = folder / (key + ".png")
        if not dest.exists():
            dest.write_bytes(raw)
        return {"badge": key}

    @app.get("/badges/{key}")
    def logo(key: str):
        need(
            len(key) == 64 and all(c in "0123456789abcdef" for c in key),
            "Неизвестный логотип.",
        )
        path = folder / (key + ".png")
        need(path.is_file(), "Логотип не найден.")
        return FileResponse(path, media_type="image/png")

    @app.get("/cups/{cup}/protocol")
    def protocol(cup: str, req: Request):
        auth(req, roles=[])
        t, journal = db.protocol(cup)
        return {"tournament": project(t, "owner"), "journal": journal}

    @app.post("/cups/{cup}/demo/{match}")
    def archive(cup: str, match: str, req: Request, file: UploadFile):
        role, token = auth(req, cup, ["server", "archive"])

        def find_record(t):
            if role != "owner":
                m = current(t)
                need(
                    active(t) == match
                    and m.get("stopped_at")
                    and m.get("record_id")
                    and not m.get("recording"),
                    "Не завершена запись карты.",
                )
                need((role == "server") == bool(t.get("practice")), "Проверьте режим.")
            for game in t["matches"]:
                for record in game["maps"]:
                    if record.get("id") == match:
                        return record, game
                if game["id"] == match and (
                    game is current(t) or game["status"] == "done"
                ):
                    need(
                        not game.get("recording") and not game.get("pending"),
                        "Сначала остановите запись и дождитесь сервера.",
                    )
                    return game, game
            raise Conflict("Неизвестная карта.")

        find_record(db.get(cup))
        key = uid()
        dest = folder / (key + ".dem")
        sha = hashlib.sha256()
        size = 0
        try:
            with dest.open("xb") as out:
                while block := file.file.read(1024**2):
                    if size == 0:
                        need(
                            block.startswith(b"PBDEMS2\x00"),
                            "Нужна запись CS2 в формате .dem.",
                        )
                    size += len(block)
                    need(size <= 2 * 1024**3, "Файл больше 2 ГБ.")
                    sha.update(block)
                    out.write(block)
                need(size >= 1024, "Файл слишком короткий.")

            def attach(t):
                record, game = find_record(t)
                need(not record["demo"], "Запись уже сохранена.")
                record["demo"] = {"key": key, "size": size, "sha256": sha.hexdigest()}
                if game["id"] == match:
                    game["demo"] = record["demo"]
                return f"Файл демо {match} сохранён. Проверьте воспроизведение."

            if role != "owner":
                need(
                    hmac.compare_digest(
                        sha.hexdigest().encode(),
                        req.headers.get("x-stk-sha256", "").encode(),
                    ),
                    "Контрольная сумма не совпала.",
                )
            auth(req, cup, ["server", "archive"])
            db.change(cup, attach, who=role, grant=token if role != "owner" else None)
        except Exception:
            dest.unlink(missing_ok=True)
            raise
        return {"size": size, "sha256": sha.hexdigest()}

    @app.get("/archive/{key}")
    def download(key: str, req: Request):
        auth(req, roles=[])
        need(
            len(key) == 16 and all(c in "0123456789abcdef" for c in key),
            "Неизвестный файл.",
        )
        path = folder / (key + ".dem")
        need(path.is_file(), "Файл не найден.")
        return FileResponse(path, filename=path.name)

    @app.post("/api/v1/internal/cs2/events")
    async def receive(req: Request):
        raw = await req.body()
        if (
            not live
            or len(raw) > 256 * 1024
            or not hmac.compare_digest(
                bridge.signature(secret, raw).encode(),
                req.headers.get("x-stk-signature", "").encode(),
            )
        ):
            raise PermissionError
        try:
            e = json.loads(raw)
            need(
                e["server_id"] == config("SERVER_ID")
                and isinstance(e["event_id"], str)
                and 0 < len(e["event_id"]) <= 64
                and security.HEX_ID.fullmatch(e["match_id"]),
                "Проверьте сервер и событие.",
            )
            applied = await run_in_threadpool(
                db.change,
                "",
                lambda t: bridge.ingest(t, e) if not t.get("practice") else False,
                binding=e["match_id"],
                key="cs:" + e["event_id"],
                who="cs2",
            )
        except (ValueError, KeyError, TypeError, AttributeError):
            raise Conflict("Неверное событие CS2.")
        return {"applied": applied}

    @app.post("/cups/{cup}/station")
    def station(cup: str, req: Request, data: dict):
        role, token = auth(req, cup, practice.RIG_ROLES)
        if role not in practice.RIG_ROLES:
            raise PermissionError
        t = db.get(cup)
        mid = active(t)
        need(
            mid and mid == data.get("match") == db.permission(token)["match"],
            "Карта сменилась.",
        )
        if role == "camera":
            need(t["live"], "Камера доступна только с игровым сервером.")
            if data.get("check") is True:
                return {"match": mid}
            status = stations.camera(mid, data.get("session"), data.get("camera", {}))
            stations.report(mid, role, req.client.host)
            return {"focus": practice.camera_plan(t, status["cue"])}
        stations.report(
            mid,
            role,
            req.client.host,
            data.get("session", "") if role == "server" else None,
        )
        if role == "archive":
            need(t["live"] and not t.get("practice"), "Нужен турнир.")
            return {"upload": practice.plan(t)["upload"]}
        need(t.get("practice") and data.get("session"), "Нужен тестовый сервер.")
        try:
            if (
                data.get("events")
                or data.get("ack")
                or data.get("exit") is not None
                or data.get("issue")
            ):
                db.change(
                    cup,
                    lambda state: practice.practice_report(state, data),
                    grant=token,
                    who="cs2",
                )
                t = db.get(cup)
        except (ValueError, TypeError, KeyError, IndexError, AttributeError):
            raise Conflict("Неизвестный формат события.")
        return practice.plan(t)

    @app.get("/cups/{cup}/obs/invite/{kind}")
    def check_obs_invite(cup: str, kind: str, req: Request):
        if kind not in ("agent", "overlay"):
            raise PermissionError
        role, token = auth(req, cup, [kind])
        if role != kind:
            raise PermissionError
        t = db.get(cup)
        match = active(t)
        if not t["live"] or not match or db.permission(token)["match"] != match:
            raise PermissionError
        return {"match": match}

    @app.post("/cups/{cup}/obs")
    def obs(cup: str, req: Request, data: dict):
        role, token = auth(req, cup, ["agent"])
        stamp = time.time()
        jpeg = data.get("preview")
        if jpeg:
            try:
                need(
                    isinstance(jpeg, str)
                    and len(jpeg) < 180000
                    and base64.b64decode(jpeg, validate=True).startswith(
                        b"\xff\xd8\xff"
                    ),
                    "Нужен JPEG.",
                )
            except ValueError:
                raise Conflict("Проверьте кадр OBS.")

        def report(t):
            need(active(t) == data.get("match") and t["live"], "Проверьте ID карты.")
            t["obs"] = {
                "at": stamp,
                "scene": str(data.get("scene", ""))[:48],
                "stream": data.get("stream") is True,
                "record": data.get("record") is True,
                "duration": data.get("duration")
                if type(data.get("duration")) is int
                and 0 <= data["duration"] <= 86400000
                else None,
                "buffer": data.get("buffer") is True,
                "saved": str(data.get("saved", ""))[:16],
                "replaying": data.get("replaying") is True,
                "issue": str(data.get("issue", ""))[:110],
            }
            return ""

        db.change(cup, report, grant=token if role == "agent" else None)
        stations.report(data["match"], "agent", req.client.host)
        if jpeg:
            if len(previews) > 16:
                previews.clear()
            previews[data["match"]] = (stamp, jpeg)
        else:
            previews.pop(data["match"], None)
        t = db.get(cup)
        return {
            "scene": t["scene"],
            **(
                {"save": t["save_clip"]}
                if time.time() - t.get("save_at", 0) < 8
                else {}
            ),
            **(
                {"replay": t["replay"]}
                if t.get("replay") and time.time() - t["replay"]["at"] < 8
                else {}
            ),
            "wait": max(0, t["effect"] + t["delay"] - time.time()),
            "match": active(t),
        }

    @app.post("/media/auth")
    def media(data: dict):
        # HTTP auth callback for the dedicated private MediaMTX instance.
        token = data.get("token") or data.get("password") or data.get("user") or ""
        if not isinstance(token, str):
            raise PermissionError
        grant = db.permission(token)
        need(
            (grant["role"], data.get("action"))
            in (("watch", "read"), ("publish", "publish")),
            "Нет доступа.",
        )
        need(
            active(db.get(grant["cup"])) == grant["match"]
            and data.get("path") == "stk/" + grant["match"],
            "Проверьте канал.",
        )
        return {"ok": True}

    app.mount("/", StaticFiles(directory=HERE / "web", html=True))
    return app
