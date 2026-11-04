"""Read/write repo .env for organizer admin (no secret logging)."""

from __future__ import annotations

import os
from pathlib import Path

from app.application.commands.finalize_demo import resolve_repo_root
from app.infrastructure.env_bootstrap import required_boot_keys
from app.infrastructure.env_file import (
    EnvLine,
    assignments,
    example_catalog,
    is_secret_key,
    needs_restart,
    parse_dotenv,
    parse_import,
    render_dotenv,
    upsert_values,
    validate_key,
)

_MAX_VALUE_LEN = 8_000
_PATH_KEYS = frozenset({"STK_ENV_FILE", "STK_ENV_EXAMPLE"})


class EnvFileError(Exception):
    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


def _confine_dotenv(path: Path, repo: Path) -> Path:
    resolved = path.expanduser().resolve()
    root = repo.expanduser().resolve()
    if not resolved.name.startswith(".env"):
        raise EnvFileError("файл настроек должен называться .env…")
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise EnvFileError("файл настроек должен лежать в каталоге проекта") from exc
    return resolved


def _reject_path_keys(values: dict[str, str]) -> None:
    for key in values:
        if key in _PATH_KEYS:
            raise EnvFileError(f"{key}: путь к файлу настроек из админки не меняют")


def env_file_path() -> Path:
    repo = resolve_repo_root()
    raw = (os.environ.get("STK_ENV_FILE") or "").strip()
    if raw:
        path = Path(raw)
        if not path.is_absolute():
            path = repo / path
    else:
        path = repo / ".env"
    return _confine_dotenv(path, repo)


def example_file_path() -> Path:
    repo = resolve_repo_root()
    raw = (os.environ.get("STK_ENV_EXAMPLE") or "").strip()
    if raw:
        path = Path(raw)
        if not path.is_absolute():
            path = repo / path
    else:
        path = repo / ".env.example"
    return _confine_dotenv(path, repo)


def _read_text(path: Path) -> str:
    if not path.is_file():
        return ""
    return path.read_text(encoding="utf-8")


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file():
        bak = path.with_name(path.name + ".bak")
        bak.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    path.write_text(text, encoding="utf-8")


def _apply_process(values: dict[str, str]) -> None:
    for key, value in values.items():
        os.environ[key] = value


def list_env(*, reveal: bool = False) -> dict:
    path = env_file_path()
    example = example_file_path()
    file_text = _read_text(path)
    lines = parse_dotenv(file_text) if file_text else []
    current = assignments(lines)
    if example.is_file():
        order, groups, helps = example_catalog(_read_text(example))
    else:
        order, groups, helps = [], {}, {}

    seen: set[str] = set()
    items: list[dict] = []

    def add_key(key: str) -> None:
        if key in seen:
            return
        seen.add(key)
        set_in_file = key in current
        secret = is_secret_key(key)
        value = current.get(key, "")
        item: dict = {
            "key": key,
            "group": groups.get(key) or "Ещё на этом стенде",
            "secret": secret,
            "set": set_in_file,
            "required_at_boot": key in required_boot_keys(),
            "restart": needs_restart(key),
            "help": helps.get(key, ""),
            "value": None if secret and not reveal else value,
        }
        if item["required_at_boot"] and not (value or "").strip():
            item["missing_required"] = True
        items.append(item)

    for key in order:
        add_key(key)
    for key in current:
        add_key(key)

    try:
        shown_path = str(path.relative_to(resolve_repo_root().resolve())).replace("\\", "/")
    except ValueError:
        shown_path = path.name

    return {
        "path": shown_path,
        "exists": path.is_file(),
        "items": items,
    }


def export_env() -> dict:
    path = env_file_path()
    if not path.is_file():
        raise EnvFileError("файла .env ещё нет")
    return {"filename": path.name, "content": path.read_text(encoding="utf-8")}


def upsert_env(values: dict[str, str], *, apply_process: bool = True) -> dict:
    if not values:
        raise EnvFileError("нечего сохранять")
    clean: dict[str, str] = {}
    for raw_key, raw_value in values.items():
        key = validate_key(raw_key)
        if raw_value is None:
            raise EnvFileError(f"{key}: пустое значение передайте как строку")
        value = str(raw_value)
        if len(value) > _MAX_VALUE_LEN:
            raise EnvFileError(f"{key}: значение слишком длинное")
        if "\n" in value or "\r" in value:
            raise EnvFileError(f"{key}: перевод строки в значении нельзя")
        clean[key] = value
    _reject_path_keys(clean)

    path = env_file_path()
    lines = parse_dotenv(_read_text(path)) if path.is_file() else []
    next_lines = upsert_values(lines, clean)
    _write_text(path, render_dotenv(next_lines))
    if apply_process:
        _apply_process(clean)
    return {
        "ok": True,
        "updated": sorted(clean),
        "restart_needed": any(needs_restart(k) for k in clean),
        "exists": True,
    }


def import_env(content: str, *, mode: str = "merge", apply_process: bool = True) -> dict:
    mode_n = (mode or "merge").strip().lower()
    if mode_n not in {"merge", "replace"}:
        raise EnvFileError("режим import: merge или replace")
    try:
        incoming = parse_import(content)
    except ValueError as exc:
        raise EnvFileError(str(exc)) from exc
    incoming_values = assignments(incoming)
    _reject_path_keys(incoming_values)
    path = env_file_path()
    if mode_n == "replace":
        _write_text(path, render_dotenv(incoming))
        applied = incoming_values
    else:
        lines = parse_dotenv(_read_text(path)) if path.is_file() else []
        next_lines = upsert_values(lines, incoming_values)
        _write_text(path, render_dotenv(next_lines))
        applied = incoming_values
    if apply_process:
        _apply_process(applied)
    return {
        "ok": True,
        "mode": mode_n,
        "updated": sorted(applied),
        "restart_needed": any(needs_restart(k) for k in applied),
        "exists": True,
    }


def load_lines(path: Path | None = None) -> list[EnvLine]:
    target = path or env_file_path()
    return parse_dotenv(_read_text(target)) if target.is_file() else []
