"""Parse / write dotenv files without logging secret values."""

from __future__ import annotations

import re
from dataclasses import dataclass

KEY_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")
_ASSIGN_RE = re.compile(r"^(?:export\s+)?([A-Z][A-Z0-9_]*)=(.*)$")
_SECRET_MARKERS = ("PASSWORD", "SECRET", "TOKEN", "PASSPHRASE", "CREDENTIAL", "PRIVATE")
_RESTART_PREFIXES = ("MYSQL_", "DATABASE_URL", "API_HOST", "API_PORT", "API_PUBLISH_PORT")
_SECTION_RE = re.compile(r"^#\s*-{2,}\s*(.+?)\s*-{2,}\s*$")

FILL_FROM_SCRATCH_SECTION = "Заполнить с нуля"

# Keys in that block that may stay empty (OBS, Steam, SRT, путь к CS2 on platform-only, и т.д.).
OPTIONAL_FILL_KEYS = frozenset(
    {
        "MYSQL_ROOT_PASSWORD",
        "MYSQL_SSL_CA",
        "CS2_INSTALL_DIR",
        "STK_OBS_PASSWORD",
        "STEAM_WEB_API_KEY",
        "MEDIAMTX_AUTH_SECRET",
        "TURN_SECRET",
        "MEDIAMTX_SRT_PUBLISH_PASSPHRASE",
        "MEDIAMTX_SRT_READ_PASSPHRASE",
        "CS2_RCON_PASSWORD",
    }
)


def optional_fill_keys() -> frozenset[str]:
    return OPTIONAL_FILL_KEYS


@dataclass
class EnvLine:
    kind: str  # blank | comment | assign
    raw: str
    key: str | None = None
    value: str | None = None


def is_secret_key(key: str) -> bool:
    upper = key.upper()
    if upper.endswith("_KEY"):
        return True
    return any(mark in upper for mark in _SECRET_MARKERS)


def needs_restart(key: str) -> bool:
    upper = key.upper()
    return upper.startswith(_RESTART_PREFIXES) or upper in {
        "MYSQL_SSL",
        "MYSQL_SSL_CA",
        "DATABASE_URL",
    }


def unquote_value(raw: str) -> str:
    value = raw.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
        return value[1:-1]
    return value


def quote_value(value: str) -> str:
    if value == "" or any(ch in value for ch in ' \t#"\'\n'):
        escaped = value.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{escaped}"'
    return value


def parse_dotenv(text: str) -> list[EnvLine]:
    lines: list[EnvLine] = []
    for raw in text.splitlines():
        stripped = raw.strip()
        if stripped == "":
            lines.append(EnvLine(kind="blank", raw=raw))
            continue
        if stripped.startswith("#"):
            lines.append(EnvLine(kind="comment", raw=raw))
            continue
        match = _ASSIGN_RE.match(stripped)
        if not match:
            # Keep unknown lines as comments so a rewrite does not drop them.
            lines.append(EnvLine(kind="comment", raw=raw))
            continue
        lines.append(
            EnvLine(
                kind="assign",
                raw=raw,
                key=match.group(1),
                value=unquote_value(match.group(2)),
            )
        )
    return lines


def render_dotenv(lines: list[EnvLine]) -> str:
    out: list[str] = []
    for line in lines:
        if line.kind == "assign" and line.key:
            out.append(f"{line.key}={quote_value(line.value or '')}")
        else:
            out.append(line.raw)
    text = "\n".join(out)
    if text and not text.endswith("\n"):
        text += "\n"
    return text


def assignments(lines: list[EnvLine]) -> dict[str, str]:
    result: dict[str, str] = {}
    for line in lines:
        if line.kind == "assign" and line.key:
            result[line.key] = line.value or ""
    return result


def upsert_values(lines: list[EnvLine], values: dict[str, str]) -> list[EnvLine]:
    remaining = dict(values)
    next_lines: list[EnvLine] = []
    for line in lines:
        if line.kind == "assign" and line.key and line.key in remaining:
            value = remaining.pop(line.key)
            next_lines.append(
                EnvLine(kind="assign", raw="", key=line.key, value=value)
            )
        else:
            next_lines.append(line)
    if remaining:
        if next_lines and next_lines[-1].kind != "blank":
            next_lines.append(EnvLine(kind="blank", raw=""))
        next_lines.append(EnvLine(kind="comment", raw="# --- Задано из админки ---"))
        for key in remaining:
            next_lines.append(EnvLine(kind="assign", raw="", key=key, value=remaining[key]))
    return next_lines


def validate_key(key: str) -> str:
    name = (key or "").strip()
    if not KEY_RE.match(name):
        raise ValueError(f"неверное имя переменной: {key!r}")
    return name


def parse_import(text: str) -> list[EnvLine]:
    if len(text.encode("utf-8")) > 256_000:
        raise ValueError("файл больше 256 КБ")
    lines = parse_dotenv(text)
    keys = assignments(lines)
    if not keys:
        raise ValueError("в файле нет ни одной переменной KEY=value")
    for key in keys:
        validate_key(key)
    return lines


def example_catalog(
    example_text: str,
) -> tuple[list[str], dict[str, str], dict[str, str]]:
    """Key order, section title, and the plain explanation above each key."""
    order: list[str] = []
    groups: dict[str, str] = {}
    helps: dict[str, str] = {}
    section = "Прочее"
    pending: list[str] = []

    def take(key: str) -> None:
        if key in groups:
            return
        order.append(key)
        groups[key] = section
        helps[key] = " ".join(pending).strip()

    for raw in example_text.splitlines():
        stripped = raw.strip()
        if stripped == "":
            pending = []
            continue
        header = _SECTION_RE.match(stripped)
        if header:
            section = header.group(1).strip()
            pending = []
            continue
        if stripped.startswith("#"):
            body = stripped[1:].strip()
            match = _ASSIGN_RE.match(body)
            if match:
                take(match.group(1))
                pending = []
                continue
            if body:
                pending.append(body)
            continue
        match = _ASSIGN_RE.match(stripped)
        if match:
            take(match.group(1))
        pending = []
    return order, groups, helps


def example_groups(example_text: str) -> tuple[list[str], dict[str, str]]:
    """Return example key order and key → section title."""
    order, groups, _helps = example_catalog(example_text)
    return order, groups
