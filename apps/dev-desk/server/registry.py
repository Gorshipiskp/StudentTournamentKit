"""PID registry — only stop processes we started."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any


def state_dir() -> Path:
    base = Path(os.environ.get("TEMP") or os.environ.get("TMP") or ".")
    path = base / "stk-dev-desk"
    path.mkdir(parents=True, exist_ok=True)
    return path


def registry_path() -> Path:
    return state_dir() / "pids.json"


def context_path() -> Path:
    return state_dir() / "context.json"


def load_context() -> dict[str, Any]:
    path = context_path()
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def save_context(data: dict[str, Any]) -> None:
    path = context_path()
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    tmp.replace(path)


def set_match_id(match_id: str | None) -> None:
    data = load_context()
    clean = (match_id or "").strip()
    if clean:
        data["match_id"] = clean
    else:
        data.pop("match_id", None)
    save_context(data)


def get_match_id() -> str | None:
    raw = load_context().get("match_id")
    if isinstance(raw, str) and raw.strip():
        return raw.strip()
    return None


def load_registry() -> dict[str, Any]:
    path = registry_path()
    if not path.is_file():
        return {"processes": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"processes": {}}
    if not isinstance(data, dict):
        return {"processes": {}}
    procs = data.get("processes")
    if not isinstance(procs, dict):
        data["processes"] = {}
    return data


def save_registry(data: dict[str, Any]) -> None:
    path = registry_path()
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    tmp.replace(path)


def remember_pid(process_id: str, pid: int, *, command: str) -> None:
    data = load_registry()
    procs: dict[str, Any] = data.setdefault("processes", {})
    procs[process_id] = {
        "pid": int(pid),
        "command": command,
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    save_registry(data)


def forget_pid(process_id: str) -> None:
    data = load_registry()
    procs: dict[str, Any] = data.setdefault("processes", {})
    procs.pop(process_id, None)
    save_registry(data)


def tracked_pid(process_id: str) -> int | None:
    data = load_registry()
    entry = data.get("processes", {}).get(process_id)
    if not isinstance(entry, dict):
        return None
    pid = entry.get("pid")
    return int(pid) if isinstance(pid, int) else None


def pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        return _windows_pid_alive(pid)
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def _windows_pid_alive(pid: int) -> bool:
    import subprocess

    try:
        out = subprocess.run(
            ["tasklist", "/FI", f"PID eq {pid}", "/NH"],
            capture_output=True,
            text=True,
            check=False,
        )
        return str(pid) in (out.stdout or "")
    except OSError:
        return False
