"""Platform diagnostics for the organizer admin screen."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, datetime
from typing import Any

from app.application.commands.get_match_health import (
    DEGRADED,
    HEALTHY,
    OFFLINE,
    UNKNOWN,
    get_match_health,
)
from app.application.unit_of_work import UnitOfWork
from app.domain.game_server.entities import GameServer
from app.infrastructure.logging_file import log_dir
from app.infrastructure.persistence.db import check_database
from app.infrastructure.realtime.overlay_hub import overlay_hub

_RANK = {HEALTHY: 0, UNKNOWN: 1, DEGRADED: 2, OFFLINE: 3}
_HEARTBEAT_OK_SECONDS = 90


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


def _redact_url(url: str) -> str:
    """Drop user:password from URLs before they reach the admin UI."""
    raw = (url or "").strip()
    if not raw:
        return raw
    parts = urllib.parse.urlsplit(raw)
    if parts.username is None and parts.password is None:
        return raw
    host = parts.hostname or ""
    if parts.port:
        host = f"{host}:{parts.port}"
    return urllib.parse.urlunsplit(
        (parts.scheme, host, parts.path, parts.query, parts.fragment)
    )


def _http_get_json(url: str) -> Any:
    opener = urllib.request.build_opener(_NoRedirect)
    req = urllib.request.Request(url, method="GET")
    with opener.open(req, timeout=1.5) as resp:
        return json.loads(resp.read().decode("utf-8") or "{}")


def _check(
    *,
    id: str,
    title: str,
    status: str,
    where: str,
    why: str,
    fix: str | None = None,
) -> dict[str, Any]:
    row: dict[str, Any] = {
        "id": id,
        "title": title,
        "status": status,
        "where": where,
        "why": why,
    }
    if fix:
        row["fix"] = fix
    return row


def collect_platform_diagnostics(uow: UnitOfWork) -> dict[str, Any]:
    now = datetime.now(UTC)
    checks: list[dict[str, Any]] = []
    checks.append(_database_check())
    checks.append(_mysql_host_check())
    checks.extend(_mediamtx_checks(has_live=_has_live_match(uow)))
    checks.append(_ice_host_check())
    checks.extend(_game_server_checks(uow, now))

    matches = _match_rows(uow)
    worst = HEALTHY
    for row in checks:
        worst = _worse(worst, row["status"])
    for m in matches:
        worst = _worse(worst, m["overall"])

    bad = sum(1 for c in checks if c["status"] not in (HEALTHY, UNKNOWN))
    bad += sum(1 for m in matches if m["overall"] not in (HEALTHY, UNKNOWN))
    if worst == HEALTHY:
        summary = "Всё в порядке"
    elif worst == UNKNOWN:
        summary = "Часть систем не удалось проверить"
    else:
        summary = f"Проблем: {bad}" if bad else "Есть замечания"

    patch = _live_patch_check()
    if patch is not None:
        checks.append(patch)
        worst = _worse(worst, patch["status"])

    return {
        "checked_at": now.isoformat(),
        "overall": worst,
        "summary": summary,
        "checks": checks,
        "matches": matches,
    }


def _live_patch_check() -> dict[str, Any] | None:
    path = log_dir() / "live-applied-platform.json"
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError:
        return None
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return _check(
            id="live_patch",
            title="Правка эфира",
            status=DEGRADED,
            where="сервер платформы",
            why="Запись о последней правке не читается.",
            fix="Следующая отправка в ветку live попробует снова.",
        )
    if not isinstance(data, dict):
        return None
    status = str(data.get("status") or "")
    if status == "failed":
        return _check(
            id="live_patch",
            title="Правка эфира",
            status=DEGRADED,
            where="сервер платформы",
            why="Новая сборка не ожила, осталась прежняя.",
            fix="Нужна следующая отправка в ветку live.",
        )
    if data.get("api") == "skipped_schema":
        return _check(
            id="live_patch",
            title="Правка эфира",
            status=DEGRADED,
            where="сервер платформы",
            why="В правке была смена базы, служба матча её не взяла.",
            fix="Смену базы делают до матча.",
        )
    if data.get("overlay") == "waiting_scene" or data.get("bridge") == "waiting_phase":
        return _check(
            id="live_patch",
            title="Правка эфира",
            status=UNKNOWN,
            where="эфир",
            why="Правка ждёт паузы.",
        )
    if status == "applied":
        return _check(
            id="live_patch",
            title="Правка эфира",
            status=HEALTHY,
            where="эфир",
            why="Последняя сборка уже на месте.",
        )
    return None


def _worse(a: str, b: str) -> str:
    return a if _RANK.get(a, 1) >= _RANK.get(b, 1) else b


def _has_live_match(uow: UnitOfWork) -> bool:
    return any(m.status == "live" for m in uow.matches.list_active(limit=20))


def _database_check() -> dict[str, Any]:
    host = (os.getenv("MYSQL_HOST") or "127.0.0.1").strip()
    port = (os.getenv("MYSQL_PORT") or "3306").strip()
    where = f"MySQL {host}:{port}"
    if check_database():
        return _check(
            id="database",
            title="База данных",
            status=HEALTHY,
            where=where,
            why="База отвечает. Турниры и матчи можно читать.",
        )
    return _check(
        id="database",
        title="База данных",
        status=OFFLINE,
        where=where,
        why="Нет ответа от базы. Админка уже открыта, но сохранить турнир или матч не получится.",
        fix="Запусти MySQL или в «Переменных» поправь MYSQL_HOST / MYSQL_PORT / пароль. Потом перезапусти API.",
    )


def _mysql_host_check() -> dict[str, Any]:
    flag = (os.getenv("STK_BROADCAST") or "").strip().lower()
    host = (os.getenv("MYSQL_HOST") or "").strip()
    where = "Переменные: MYSQL_HOST"
    if flag in ("1", "true", "yes") and host.lower() == "mysql":
        return _check(
            id="mysql_host",
            title="Хост базы для боя",
            status=OFFLINE,
            where=where,
            why="В боевом режиме MYSQL_HOST=mysql — это имя контейнера из домашнего compose, не Timeweb.",
            fix="В «Переменных» укажи настоящий хост базы Timeweb и перезапусти API.",
        )
    return _check(
        id="mysql_host",
        title="Хост базы для боя",
        status=HEALTHY,
        where=where,
        why="Имя хоста базы допустимо."
        if host
        else "MYSQL_HOST не задан — берётся 127.0.0.1 (локальная разработка).",
    )


def _mediamtx_checks(*, has_live: bool) -> list[dict[str, Any]]:
    api = (os.getenv("MEDIAMTX_API_URL") or "").rstrip("/")
    public = _redact_url((os.getenv("MEDIAMTX_PUBLIC_URL") or "http://127.0.0.1:8889").rstrip("/"))
    api_shown = _redact_url(api)
    if not api:
        return [
            _check(
                id="mediamtx",
                title="Приём эфира",
                status=UNKNOWN,
                where="MEDIAMTX_API_URL",
                why="Не задан адрес управления приёмом эфира — не можем спросить, жив ли он.",
                fix="В «Переменных» укажи MEDIAMTX_API_URL=http://127.0.0.1:9997",
            )
        ]
    try:
        body = _http_get_json(f"{api}/v3/paths/list")
    except urllib.error.HTTPError as exc:
        return [
            _check(
                id="mediamtx",
                title="Приём эфира",
                status=OFFLINE,
                where=api_shown,
                why=f"Служба приёма эфира ответила ошибкой {exc.code}.",
                fix="Перезапусти MediaMTX: docker compose --profile whip up -d mediamtx",
            )
        ]
    except Exception:
        return [
            _check(
                id="mediamtx",
                title="Приём эфира",
                status=OFFLINE,
                where=api_shown,
                why="Служба приёма эфира не отвечает. Комментаторы не увидят картинку, SRT тоже не примется.",
                fix="Подними MediaMTX: docker compose --profile whip up -d mediamtx (порты 8889 и 8890).",
            )
        ]

    items = body.get("items") or []
    stk_ready = [
        p
        for p in items
        if str(p.get("name") or "").startswith("stk/") and p.get("ready")
    ]
    cs2_ready = [
        p
        for p in items
        if str(p.get("name") or "").startswith("cs2/") and p.get("ready")
    ]
    out = [
        _check(
            id="mediamtx",
            title="Приём эфира",
            status=HEALTHY,
            where=api_shown,
            why=f"Служба жива. Публичный вход: {public}",
        )
    ]
    if stk_ready:
        names = ", ".join(str(p.get("name")) for p in stk_ready[:4])
        out.append(
            _check(
                id="whip",
                title="Картинка комментаторам",
                status=HEALTHY,
                where=names,
                why="OBS отдаёт сведённую программу. /watch может показать эфир.",
            )
        )
    elif has_live:
        out.append(
            _check(
                id="whip",
                title="Картинка комментаторам",
                status=DEGRADED,
                where=f"{public}/stk/<матч>/whip",
                why="Матч идёт, но OBS ещё не публикует WHIP. Комментаторы ждут картинку.",
                fix="На ПК OBS: Service WHIP, Start Streaming. URL выдаёт пульт / кнопка whip-publish.",
            )
        )
    else:
        out.append(
            _check(
                id="whip",
                title="Картинка комментаторам",
                status=HEALTHY,
                where=f"{public}/stk/<матч>",
                why="Публикации нет — так и должно быть, пока OBS не начал эфир.",
            )
        )
    if cs2_ready:
        names = ", ".join(str(p.get("name")) for p in cs2_ready[:4])
        out.append(
            _check(
                id="srt",
                title="Поток CS (выезд)",
                status=HEALTHY,
                where=names,
                why="Идёт картинка CS по SRT. На ПК OBS её можно взять источником.",
            )
        )
    else:
        out.append(
            _check(
                id="srt",
                title="Поток CS (выезд)",
                status=HEALTHY,
                where="SRT порт 8890, path cs2/<матч>",
                why="Сейчас нет SRT-потока CS. На одном ПК это нормально (захват в OBS). На выезде режиссёр должен слать SRT.",
            )
        )
    return out


def _ice_host_check() -> dict[str, Any]:
    hosts = (os.getenv("MEDIAMTX_WEBRTC_ADDITIONAL_HOSTS") or "").strip()
    where = "Переменные: MEDIAMTX_WEBRTC_ADDITIONAL_HOSTS"
    if not hosts or hosts in {"127.0.0.1", "localhost"}:
        return _check(
            id="ice",
            title="Доступ /watch с другого компьютера",
            status=DEGRADED,
            where=where,
            why="Сейчас указан только этот компьютер (127.0.0.1). С другого ПК картинка эфира может не склеиться.",
            fix="В «Переменных» укажи LAN- или публичный IP этого ПК / VPS, затем пересоздай контейнер MediaMTX.",
        )
    return _check(
        id="ice",
        title="Доступ /watch с другого компьютера",
        status=HEALTHY,
        where=where,
        why=f"Клиентам отдаётся адрес {hosts}.",
    )


def _game_server_checks(uow: UnitOfWork, now: datetime) -> list[dict[str, Any]]:
    servers = uow.game_servers.list(limit=50)
    if not servers:
        return [
            _check(
                id="game_servers",
                title="Игровые серверы",
                status=UNKNOWN,
                where="Реестр dedicated / Fake",
                why="В реестре нет ни одного сервера. Для репетиции это нормально (Fake). Для живого CS2 сервер нужно зарегистрировать.",
                fix="Локально: scripts/live-cs2-local.ps1 или dedicated + Bridge. Fake-матч сервер не требует.",
            )
        ]
    out: list[dict[str, Any]] = []
    for srv in servers:
        out.append(_one_server_check(srv, now))
    return out


def _one_server_check(srv: GameServer, now: datetime) -> dict[str, Any]:
    where = srv.endpoint_url or srv.host or srv.id
    title = f"Игровой сервер {srv.id}"
    if srv.id == "srv_fake" or srv.id.startswith("srv_fake"):
        return _check(
            id=f"gs:{srv.id}",
            title=title,
            status=HEALTHY,
            where=where or "Fake",
            why="Тестовый сервер. Dedicated не нужен.",
        )
    hb = srv.last_heartbeat
    if hb is None:
        return _check(
            id=f"gs:{srv.id}",
            title=title,
            status=DEGRADED,
            where=str(where),
            why="Нет пульса от Bridge. Dedicated не запущен или плагин не достучался до API на порту 8000.",
            fix="Запусти dedicated (не клиент Steam). Скопируй свежий STK.Bridge.dll. Проверь PlatformUrl в config.json.",
        )
    if hb.tzinfo is None:
        hb = hb.replace(tzinfo=UTC)
    age = int((now - hb).total_seconds())
    ver = srv.bridge_version or "?"
    if age <= _HEARTBEAT_OK_SECONDS:
        return _check(
            id=f"gs:{srv.id}",
            title=title,
            status=HEALTHY,
            where=str(where),
            why=f"Пульс {age} с назад. Плагин {ver}.",
        )
    return _check(
        id=f"gs:{srv.id}",
        title=title,
        status=DEGRADED,
        where=str(where),
        why=f"Последний пульс {age} с назад — сервер затих.",
        fix="Открой окно dedicated. Если его нет — запусти start-dedicated.bat. Затем stk_status в консоли сервера.",
    )


def _match_rows(uow: UnitOfWork) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for match in uow.matches.list_active(limit=20):
        try:
            health = get_match_health(uow, match_id=match.id)
        except KeyError:
            continue
        problems = _match_problems(health)
        overlay_n = overlay_hub.subscriber_count(match.id)
        if overlay_n == 0:
            problems.append(
                {
                    "title": "Табло в OBS",
                    "why": "Никто не подписан на оверлей этого матча (Browser Source закрыт).",
                    "fix": "В OBS открой источник оверлея: /overlay/" + match.id,
                }
            )
        overall = health.get("overall") or UNKNOWN
        if problems and overall == HEALTHY:
            overall = DEGRADED
        rows.append(
            {
                "match_id": match.id,
                "status": match.status,
                "map": match.map_name,
                "overall": overall,
                "overlay_viewers": overlay_n,
                "problems": problems,
            }
        )
    return rows


def _match_problems(health: dict[str, Any]) -> list[dict[str, str]]:
    comps = health.get("components") or {}
    out: list[dict[str, str]] = []
    mapping = (
        (
            "agent",
            "Агент на ПК OBS",
            "Сцены в OBS сами не сменятся.",
            "Запусти Director Agent на компьютере, где крутится OBS.",
        ),
        (
            "obs",
            "OBS",
            "OBS не на связи с агентом.",
            "Открой OBS. Проверь, что включён WebSocket (или Fake OBS на репетиции).",
        ),
        (
            "overlay",
            "Табло",
            "Снимок табло старый или его нет.",
            "Обнови Browser Source оверлея. Если API только что подняли — подожди пульс Bridge.",
        ),
        (
            "game_server",
            "Сервер матча",
            "Нет живого состава с dedicated.",
            "Dedicated должен быть запущен, MatchId как у этого матча (stk_matchid).",
        ),
        (
            "whip",
            "Картинка /watch",
            "Нет публикации WHIP для комментаторов.",
            "OBS → WHIP Start Streaming на path stk/ этого матча.",
        ),
    )
    for key, title, why, fix in mapping:
        row = comps.get(key) or {}
        status = row.get("status")
        if status not in (DEGRADED, OFFLINE):
            continue
        detail = row.get("detail") or row.get("raw")
        out.append(
            {
                "title": title,
                "why": f"{why} ({detail})" if detail else why,
                "fix": fix,
            }
        )
    return out
