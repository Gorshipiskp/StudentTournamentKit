"""Load repo .env into the process and refuse boot when required keys are empty."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from app.application.commands.finalize_demo import resolve_repo_root
from app.infrastructure.env_file import (
    FILL_FROM_SCRATCH_SECTION,
    assignments,
    example_catalog,
    optional_fill_keys,
    parse_dotenv,
)


class EnvBootError(RuntimeError):
    """Missing or invalid environment for platform start."""

    def __init__(self, message: str, *, missing: list[str] | None = None) -> None:
        self.missing = missing or []
        super().__init__(message)


def env_strict() -> bool:
    """False only when STK_RELAX_ENV=1 (local tests / deliberate dev)."""
    flag = (os.environ.get("STK_RELAX_ENV") or "").strip().lower()
    return flag not in ("1", "true", "yes")


def _repo_root() -> Path:
    """Directory that holds root `.env.example` (works when cwd is apps/api)."""
    start = Path.cwd().resolve()
    for candidate in (start, *start.parents):
        if (candidate / ".env.example").is_file():
            return candidate
    return resolve_repo_root()


def _env_file_path() -> Path:
    repo = _repo_root()
    raw = (os.environ.get("STK_ENV_FILE") or "").strip()
    if raw:
        path = Path(raw)
        if not path.is_absolute():
            path = repo / path
    else:
        path = repo / ".env"
    return path.expanduser().resolve()


def _example_file_path() -> Path:
    repo = _repo_root()
    raw = (os.environ.get("STK_ENV_EXAMPLE") or "").strip()
    if raw:
        path = Path(raw)
        if not path.is_absolute():
            path = repo / path
    else:
        path = repo / ".env.example"
    return path.expanduser().resolve()


@lru_cache(maxsize=8)
def _required_boot_keys_for(example_path: str) -> frozenset[str]:
    path = Path(example_path)
    if not path.is_file():
        return frozenset(
            {
                "MYSQL_HOST",
                "MYSQL_PASSWORD",
                "CS2_WEBHOOK_SECRET",
                "STK_AGENT_TOKEN",
                "STK_SESSION_SECRET",
                "STK_ORGANIZER_PASSWORD",
            }
        )
    order, groups, _ = example_catalog(path.read_text(encoding="utf-8"))
    optional = optional_fill_keys()
    keys = [
        key
        for key in order
        if groups.get(key) == FILL_FROM_SCRATCH_SECTION and key not in optional
    ]
    return frozenset(keys)


def required_boot_keys() -> frozenset[str]:
    return _required_boot_keys_for(str(_example_file_path()))


def load_project_env() -> None:
    """Merge .env into os.environ without overriding variables already set."""
    path = _env_file_path()
    if not path.is_file():
        return
    values = assignments(parse_dotenv(path.read_text(encoding="utf-8")))
    for key, value in values.items():
        os.environ.setdefault(key, value)


def _mysql_ssl_required(environ: dict[str, str]) -> bool:
    flag = (environ.get("MYSQL_SSL") or "").strip().lower()
    return flag in ("1", "true", "yes", "required")


def _mysql_host_local(environ: dict[str, str]) -> bool:
    host = (environ.get("MYSQL_HOST") or "").strip().lower()
    return host in ("127.0.0.1", "localhost", "mysql", "")


def missing_required_env(*, environ: dict[str, str] | None = None) -> list[str]:
    """Return env key names that block platform start (empty values only)."""
    env = dict(os.environ if environ is None else environ)
    missing: list[str] = []
    for key in sorted(required_boot_keys()):
        if not (env.get(key) or "").strip():
            missing.append(key)
    if _mysql_ssl_required(env) and not _mysql_host_local(env):
        ca = (env.get("MYSQL_SSL_CA") or "").strip()
        if not ca:
            missing.append("MYSQL_SSL_CA")
    return missing


def assert_required_env() -> None:
    if not env_strict():
        return
    missing = missing_required_env()
    if not missing:
        return
    names = ", ".join(missing)
    raise EnvBootError(
        "Платформа не запущена: в .env не заполнены обязательные настройки "
        f"(блок «Заполнить с нуля»): {names}. "
        "Откройте .env или админку → Настройки. "
        "Для локальных тестов задайте STK_RELAX_ENV=1.",
        missing=missing,
    )


def bootstrap_environment() -> None:
    load_project_env()
    assert_required_env()
