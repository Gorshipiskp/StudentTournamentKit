"""Process definitions + start/stop (Windows-first)."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from server.env_load import repo_root
from server.probes import probe_process
from server.registry import (
    forget_pid,
    get_match_id,
    pid_alive,
    remember_pid,
    set_match_id,
    tracked_pid,
)

CREATE_NEW_CONSOLE = 0x00000010
CREATE_NEW_PROCESS_GROUP = 0x00000200


@dataclass(frozen=True)
class ProcessSpec:
    id: str
    title: str
    kind: str  # app | docker
    host: str
    port: int | None
    open_url: str | None
    health_url: str | None
    needs_match: bool = False


SPECS: list[ProcessSpec] = [
    ProcessSpec(
        id="api",
        title="API платформы",
        kind="app",
        host="127.0.0.1",
        port=8000,
        open_url="http://127.0.0.1:8000/health",
        health_url="http://127.0.0.1:8000/health",
    ),
    ProcessSpec(
        id="overlay",
        title="Overlay + комментаторы",
        kind="app",
        host="127.0.0.1",
        port=5173,
        open_url="http://127.0.0.1:5173/overlay-lab",
        health_url=None,
    ),
    ProcessSpec(
        id="dashboard",
        title="Организатор / режиссёр",
        kind="app",
        host="127.0.0.1",
        port=5174,
        open_url="http://127.0.0.1:5174/",
        health_url=None,
    ),
    ProcessSpec(
        id="judge",
        title="Судья",
        kind="app",
        host="127.0.0.1",
        port=5175,
        open_url="http://127.0.0.1:5175/",
        health_url=None,
    ),
    ProcessSpec(
        id="mediamtx",
        title="Картинка WHIP/WHEP",
        kind="docker",
        host="127.0.0.1",
        port=8889,
        open_url="http://127.0.0.1:8889/",
        health_url=None,
    ),
    ProcessSpec(
        id="agent",
        title="Агент режиссёра",
        kind="app",
        host="127.0.0.1",
        port=None,
        open_url=None,
        health_url=None,
        needs_match=True,
    ),
]


def get_spec(process_id: str) -> ProcessSpec | None:
    for spec in SPECS:
        if spec.id == process_id:
            return spec
    return None


def _api_python() -> Path:
    root = repo_root()
    venv = root / "apps" / "api" / ".venv" / "Scripts" / "python.exe"
    if venv.is_file():
        return venv
    return Path(sys.executable)


def _api_port() -> int:
    raw = os.environ.get("API_PORT", "8000").strip()
    try:
        return int(raw)
    except ValueError:
        return 8000


def _mediamtx_port() -> int:
    raw = (os.environ.get("MEDIAMTX_WEBRTC_PORT") or "8889").strip()
    try:
        return int(raw)
    except ValueError:
        return 8889


def resolved_specs() -> list[ProcessSpec]:
    """Apply env ports onto frozen defaults."""
    out: list[ProcessSpec] = []
    api_port = _api_port()
    mtx = _mediamtx_port()
    for spec in SPECS:
        if spec.id == "api":
            out.append(
                ProcessSpec(
                    id=spec.id,
                    title=spec.title,
                    kind=spec.kind,
                    host=spec.host,
                    port=api_port,
                    open_url=f"http://127.0.0.1:{api_port}/health",
                    health_url=f"http://127.0.0.1:{api_port}/health",
                    needs_match=spec.needs_match,
                )
            )
        elif spec.id == "mediamtx":
            out.append(
                ProcessSpec(
                    id=spec.id,
                    title=spec.title,
                    kind=spec.kind,
                    host=spec.host,
                    port=mtx,
                    open_url=f"http://127.0.0.1:{mtx}/",
                    health_url=None,
                    needs_match=spec.needs_match,
                )
            )
        else:
            out.append(spec)
    return out


def list_processes() -> list[dict[str, Any]]:
    return [describe(spec) for spec in resolved_specs()]


def describe(spec: ProcessSpec) -> dict[str, Any]:
    pid = tracked_pid(spec.id)
    managed = pid is not None and pid_alive(pid)
    if pid is not None and not pid_alive(pid):
        forget_pid(spec.id)
        pid = None
        managed = False

    if spec.port is None:
        # No TCP health — status = desk-managed PID
        mid = get_match_id()
        detail = "окно агента (PID)" if managed else "нужен match ID · Запустить"
        if mid and not managed:
            detail = f"матч {mid} · Запустить"
        elif mid and managed:
            detail = f"матч {mid} · окно агента"
        return {
            "id": spec.id,
            "title": spec.title,
            "kind": spec.kind,
            "needs_match": spec.needs_match,
            "host": spec.host,
            "port": None,
            "open_url": spec.open_url,
            "running": managed,
            "detail": detail,
            "managed": managed,
            "pid": pid if managed else None,
            "match_id": mid,
        }

    probe = probe_process(host=spec.host, port=spec.port, health_url=spec.health_url)
    return {
        "id": spec.id,
        "title": spec.title,
        "kind": spec.kind,
        "needs_match": spec.needs_match,
        "host": spec.host,
        "port": spec.port,
        "open_url": spec.open_url,
        "running": bool(probe["running"]),
        "detail": probe["detail"],
        "managed": managed,
        "pid": pid if managed else None,
        "match_id": get_match_id() if spec.needs_match else None,
    }


def _spawn(command: list[str], *, cwd: Path, env: dict[str, str] | None = None) -> int:
    creation = 0
    if os.name == "nt":
        creation = CREATE_NEW_CONSOLE | CREATE_NEW_PROCESS_GROUP
    merged = os.environ.copy()
    if env:
        merged.update(env)
    proc = subprocess.Popen(
        command,
        cwd=str(cwd),
        env=merged,
        creationflags=creation if os.name == "nt" else 0,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        stdin=subprocess.DEVNULL,
    )
    return int(proc.pid)


def _taskkill(pid: int) -> None:
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/PID", str(pid), "/T", "/F"],
            capture_output=True,
            check=False,
        )
    else:
        try:
            os.kill(pid, 15)
        except OSError:
            pass


def start_process(process_id: str, *, match_id: str | None = None) -> dict[str, Any]:
    specs = {s.id: s for s in resolved_specs()}
    spec = specs.get(process_id)
    if spec is None:
        raise KeyError(f"unknown process: {process_id}")

    if match_id and match_id.strip():
        set_match_id(match_id.strip())

    current = describe(spec)
    if current["running"]:
        return {**current, "note": "уже работает"}

    root = repo_root()
    starters: dict[str, Callable[[], tuple[int, str]]] = {
        "api": lambda: _start_api(root),
        "overlay": lambda: _start_vite(root, "overlay", 5173),
        "dashboard": lambda: _start_vite(root, "dashboard", 5174),
        "judge": lambda: _start_vite(root, "judge", 5175),
        "mediamtx": lambda: _start_mediamtx(root),
        "agent": lambda: _start_agent(root),
    }
    starter = starters.get(process_id)
    if starter is None:
        raise ValueError(f"start not implemented: {process_id}")

    pid, command = starter()
    if process_id != "mediamtx":
        remember_pid(process_id, pid, command=command)
    return {**describe(specs[process_id]), "note": "запущено", "pid": pid}


def stop_process(process_id: str) -> dict[str, Any]:
    specs = {s.id: s for s in resolved_specs()}
    spec = specs.get(process_id)
    if spec is None:
        raise KeyError(f"unknown process: {process_id}")

    if process_id == "mediamtx":
        _stop_mediamtx(repo_root())
        return {**describe(spec), "note": "остановка docker запрошена"}

    pid = tracked_pid(process_id)
    if pid is None:
        raise ValueError(
            "процесс не запущен через Dev Desk — остановите окно вручную"
        )
    if not pid_alive(pid):
        forget_pid(process_id)
        return {**describe(spec), "note": "PID уже мёртв, реестр очищен"}

    _taskkill(pid)
    forget_pid(process_id)
    return {**describe(spec), "note": "остановлено"}


def _start_api(root: Path) -> tuple[int, str]:
    api_dir = root / "apps" / "api"
    py = _api_python()
    port = str(_api_port())
    cmd = [
        str(py),
        "-m",
        "uvicorn",
        "app.main:app",
        "--host",
        "127.0.0.1",
        "--port",
        port,
        "--reload",
    ]
    pid = _spawn(cmd, cwd=api_dir)
    return pid, " ".join(cmd)


def _start_vite(root: Path, app: str, port: int) -> tuple[int, str]:
    app_dir = root / "apps" / app
    npm = shutil.which("npm")
    if not npm:
        raise RuntimeError("npm не найден в PATH")
    if not (app_dir / "node_modules").is_dir():
        subprocess.run(
            [npm, "install"],
            cwd=str(app_dir),
            check=True,
            capture_output=True,
        )
    # npm.cmd on Windows
    cmd = [npm, "run", "dev", "--", "--host", "127.0.0.1", "--port", str(port)]
    pid = _spawn(cmd, cwd=app_dir)
    return pid, f"npm run dev -- --port {port}"


def _docker_engine_hint(stderr: str) -> str | None:
    text = (stderr or "").lower()
    if "dockerdesktoplinuxengine" in text or (
        "error during connect" in text and "cannot find the file" in text
    ):
        return "Запустите Docker Desktop и дождитесь «Engine running», затем повторите."
    if "error during connect" in text:
        return "Docker не отвечает — проверьте, что Docker Desktop запущен."
    return None


def _start_mediamtx(root: Path) -> tuple[int, str]:
    docker = shutil.which("docker")
    if not docker:
        raise RuntimeError("Docker не найден — MediaMTX не запустить")
    env_file = root / ".env"
    compose = root / "infra" / "platform" / "docker-compose.yml"
    cmd = [
        docker,
        "compose",
        "--env-file",
        str(env_file),
        "-f",
        str(compose),
        "--profile",
        "whip",
        "up",
        "-d",
        "mediamtx",
    ]
    try:
        subprocess.run(cmd, cwd=str(root), check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as exc:
        err = (exc.stderr or exc.stdout or str(exc)).strip()
        hint = _docker_engine_hint(err)
        if hint:
            raise RuntimeError(hint) from exc
        tail = err.splitlines()[-1] if err else "docker compose failed"
        raise RuntimeError(f"MediaMTX не поднялся: {tail}") from exc
    return 0, "docker compose --profile whip up -d mediamtx"


def _stop_mediamtx(root: Path) -> None:
    docker = shutil.which("docker")
    if not docker:
        raise RuntimeError("Docker не найден")
    env_file = root / ".env"
    compose = root / "infra" / "platform" / "docker-compose.yml"
    cmd = [
        docker,
        "compose",
        "--env-file",
        str(env_file),
        "-f",
        str(compose),
        "--profile",
        "whip",
        "stop",
        "mediamtx",
    ]
    subprocess.run(cmd, cwd=str(root), check=False, capture_output=True)


def _ensure_agent_exe(root: Path) -> Path:
    agent_dir = root / "apps" / "director-agent"
    exe = agent_dir / "stk-director-agent.exe"
    if exe.is_file():
        return exe
    go = shutil.which("go")
    if not go:
        raise RuntimeError(
            "нет stk-director-agent.exe и Go — соберите: cd apps/director-agent; go build -o stk-director-agent.exe ./cmd/agent"
        )
    subprocess.run(
        [go, "build", "-o", "stk-director-agent.exe", "./cmd/agent"],
        cwd=str(agent_dir),
        check=True,
        capture_output=True,
        text=True,
    )
    if not exe.is_file():
        raise RuntimeError("go build agent не создал exe")
    return exe


def _start_agent(root: Path) -> tuple[int, str]:
    mid = get_match_id()
    if not mid:
        raise ValueError("сначала задайте match ID в блоке «Матч», затем Запустить агента")
    exe = _ensure_agent_exe(root)
    token = (os.environ.get("STK_AGENT_TOKEN") or "dev_agent_token_change_me").strip()
    platform = f"http://127.0.0.1:{_api_port()}"
    cmd = [
        str(exe),
        "--platform",
        platform,
        "--match",
        mid,
        "--token",
        token,
    ]
    obs_pass = (os.environ.get("STK_OBS_PASSWORD") or "").strip()
    obs_url = (os.environ.get("STK_OBS_URL") or "ws://127.0.0.1:4455").strip()
    allow_fake = (os.environ.get("STK_ALLOW_FAKE_AGENT") or "").strip().lower() in {
        "1",
        "true",
        "yes",
    }
    if obs_pass:
        cmd.extend(["--obs-url", obs_url, "--obs-password", obs_pass])
        note = f"agent match={mid} (OBS сцены; картинка = WHIP)"
    elif allow_fake:
        cmd.extend(["--fake-obs", "--fake-webrtc"])
        note = f"agent match={mid} (STK_ALLOW_FAKE_AGENT)"
    else:
        raise ValueError(
            "нужен реальный OBS: задайте STK_OBS_PASSWORD в .env "
            "(или STK_ALLOW_FAKE_AGENT=1 только для отладки)"
        )
    agent_dir = root / "apps" / "director-agent"
    pid = _spawn(cmd, cwd=agent_dir)
    return pid, note
