"""Append API logs to logs/api.log so a later read can show what failed."""

from __future__ import annotations

import logging
import os
from pathlib import Path

_MAX_BYTES = 8 * 1024 * 1024
_ATTACHED: set[str] = set()


def repo_root() -> Path:
    here = Path(__file__).resolve()
    for candidate in (here, *here.parents):
        if (candidate / "docs" / "launch").is_dir() and (candidate / "apps" / "api").is_dir():
            return candidate
    return Path.cwd()


def log_dir() -> Path:
    override = os.environ.get("STK_LOG_DIR", "").strip()
    if override:
        return Path(override)
    return repo_root() / "logs"


def attach_log_file(component: str = "api") -> Path | None:
    """Add a file handler. A disk error must not stop the API."""
    logger = logging.getLogger("stk.log")
    try:
        directory = log_dir()
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"{component}.log"
        key = str(path.resolve())
        if key in _ATTACHED:
            return path
        _rotate(path)
        handler = logging.FileHandler(path, encoding="utf-8")
        handler.setLevel(logging.INFO)
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
        )
        root = logging.getLogger()
        root.setLevel(logging.INFO)
        root.addHandler(handler)
        for name in ("uvicorn", "uvicorn.error"):
            logging.getLogger(name).addHandler(handler)
        _ATTACHED.add(key)
        logger.info("log file %s", path)
        return path
    except OSError:
        logger.exception("log file unavailable")
        return None


def _rotate(path: Path) -> None:
    try:
        if path.is_file() and path.stat().st_size >= _MAX_BYTES:
            backup = path.with_name(path.name + ".1")
            if backup.exists():
                backup.unlink()
            path.replace(backup)
    except OSError:
        return
