"""Память приёмника: какая сборка уже стояла и замок на одну замену."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any


def read_state(path: Path) -> dict[str, Any] | None:
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError:
        return None
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict) or not isinstance(data.get("sha"), str):
        return None
    return data


def write_state(path: Path, state: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def needs_work(state: dict[str, Any] | None, sha: str, role: str) -> bool:
    """Та же сборка после отказа больше не пробуется. Ожидание паузы — пробуется."""
    if state is None or state.get("sha") != sha:
        return True
    if state.get("status") == "failed":
        return False
    if role == "laptop" and state.get("overlay") == "waiting_scene":
        return True
    if role == "laptop" and state.get("agent") == "waiting_api":
        return True
    if role == "game" and state.get("bridge") == "waiting_phase":
        return True
    return False


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        import ctypes

        kernel = ctypes.windll.kernel32
        handle = kernel.OpenProcess(0x1000, False, pid)
        if handle:
            kernel.CloseHandle(handle)
            return True
        # 5 = access denied: the process exists, we just cannot open it.
        return kernel.GetLastError() == 5
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def _lock_holder_alive(path: Path) -> bool:
    try:
        pid = int(path.read_text(encoding="ascii").strip())
    except (OSError, ValueError):
        return True
    return _pid_alive(pid)


def acquire_lock(path: Path, *, stale_seconds: int = 900) -> bool:
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        try:
            age = time.time() - path.stat().st_mtime
        except OSError:
            return False
        if age < stale_seconds and _lock_holder_alive(path):
            return False
        path.unlink(missing_ok=True)
        return acquire_lock(path, stale_seconds=stale_seconds)
    else:
        os.write(fd, str(os.getpid()).encode("ascii"))
        os.close(fd)
        return True


def release_lock(path: Path) -> None:
    try:
        owner = path.read_text(encoding="ascii").strip()
    except OSError:
        return
    if owner != str(os.getpid()):
        return
    path.unlink(missing_ok=True)
