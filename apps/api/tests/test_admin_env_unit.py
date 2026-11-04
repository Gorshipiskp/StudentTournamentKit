"""Unit: organizer .env file editor (no live secrets, temp files only)."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.application.commands import manage_env
from app.infrastructure.env_file import (
    example_catalog,
    is_secret_key,
    parse_dotenv,
    render_dotenv,
    upsert_values,
)


def test_parse_and_upsert_keeps_comments() -> None:
    text = "# hello\nMYSQL_HOST=old\n# tail\n"
    lines = parse_dotenv(text)
    next_lines = upsert_values(lines, {"MYSQL_HOST": "new.host", "STEAM_WEB_API_KEY": "k"})
    out = render_dotenv(next_lines)
    assert "MYSQL_HOST=new.host" in out
    assert "STEAM_WEB_API_KEY=k" in out
    assert "# hello" in out
    assert "# tail" in out


def test_secret_and_restart_flags() -> None:
    assert is_secret_key("STK_ORGANIZER_PASSWORD")
    assert is_secret_key("STEAM_WEB_API_KEY")
    assert is_secret_key("MEDIAMTX_AUTH_SECRET")
    assert is_secret_key("TURN_CREDENTIAL")
    assert not is_secret_key("MYSQL_HOST")
    assert not is_secret_key("MYSQL_USER")


def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(manage_env, "resolve_repo_root", lambda: tmp_path)
    env = tmp_path / ".env"
    example = tmp_path / ".env.example"
    monkeypatch.setenv("STK_ENV_FILE", str(env))
    monkeypatch.setenv("STK_ENV_EXAMPLE", str(example))
    return env


def test_env_path_rejects_non_dotenv_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sneak = tmp_path / "passwd"
    sneak.write_text("root:x\n", encoding="utf-8")
    monkeypatch.setattr(manage_env, "resolve_repo_root", lambda: tmp_path)
    monkeypatch.setenv("STK_ENV_FILE", str(sneak))
    with pytest.raises(manage_env.EnvFileError):
        manage_env.env_file_path()
    env = tmp_path / ".env"
    env.write_text("MYSQL_HOST=127.0.0.1\nSTK_AGENT_TOKEN=super-secret\n", encoding="utf-8")
    example = tmp_path / ".env.example"
    example.write_text(
        "# --- База ---\n# Адрес базы. Панель Timeweb.\nMYSQL_HOST=mysql\n"
        "# Пароль агента эфира.\nSTK_AGENT_TOKEN=\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("STK_ENV_FILE", str(env))
    monkeypatch.setenv("STK_ENV_EXAMPLE", str(example))

    hidden = manage_env.list_env(reveal=False)
    assert hidden["path"] == ".env"
    by_key = {i["key"]: i for i in hidden["items"]}
    assert by_key["MYSQL_HOST"]["value"] == "127.0.0.1"
    assert by_key["MYSQL_HOST"]["help"] == "Адрес базы. Панель Timeweb."
    assert by_key["MYSQL_HOST"]["group"] == "База"
    assert by_key["STK_AGENT_TOKEN"]["secret"] is True
    assert by_key["STK_AGENT_TOKEN"]["set"] is True
    assert by_key["STK_AGENT_TOKEN"]["value"] is None

    shown = manage_env.list_env(reveal=True)
    shown_map = {i["key"]: i for i in shown["items"]}
    assert shown_map["STK_AGENT_TOKEN"]["value"] == "super-secret"


def test_env_path_rejects_outside_repo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    outside = tmp_path / ".env"
    outside.write_text("X=1\n", encoding="utf-8")
    monkeypatch.setattr(manage_env, "resolve_repo_root", lambda: repo)
    monkeypatch.setenv("STK_ENV_FILE", str(outside))
    with pytest.raises(manage_env.EnvFileError, match="каталоге"):
        manage_env.env_file_path()


def test_upsert_rejects_env_path_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env = _isolate_env(tmp_path, monkeypatch)
    env.write_text("FOO=1\n", encoding="utf-8")
    with pytest.raises(manage_env.EnvFileError, match="STK_ENV_FILE"):
        manage_env.upsert_env({"STK_ENV_FILE": "other.env"})
    with pytest.raises(manage_env.EnvFileError, match="STK_ENV_EXAMPLE"):
        manage_env.import_env("STK_ENV_EXAMPLE=.env.other\n", mode="merge")


def test_upsert_and_export(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env = _isolate_env(tmp_path, monkeypatch)
    env.write_text("FOO=1\n", encoding="utf-8")
    monkeypatch.delenv("FOO", raising=False)
    monkeypatch.delenv("BAR", raising=False)

    result = manage_env.upsert_env({"FOO": "2", "BAR": "x"})
    assert result["ok"] is True
    assert env.read_text(encoding="utf-8").count("FOO=2") == 1
    assert "BAR=x" in env.read_text(encoding="utf-8")
    assert (tmp_path / ".env.bak").is_file()
    dumped = manage_env.export_env()
    assert "FOO=2" in dumped["content"]
    import os

    assert os.environ["FOO"] == "2"
    assert os.environ["BAR"] == "x"


def test_import_merge_and_replace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env = _isolate_env(tmp_path, monkeypatch)
    env.write_text("KEEP=yes\nOLD=1\n", encoding="utf-8")

    manage_env.import_env("OLD=2\nNEW=3\n", mode="merge")
    text = env.read_text(encoding="utf-8")
    assert "KEEP=yes" in text
    assert "OLD=2" in text
    assert "NEW=3" in text

    manage_env.import_env("ONLY=here\n", mode="replace")
    replaced = env.read_text(encoding="utf-8")
    assert "ONLY=here" in replaced
    assert "KEEP=" not in replaced


def test_every_setting_in_the_example_explains_itself() -> None:
    example = Path(__file__).resolve().parents[3] / ".env.example"
    order, groups, helps = example_catalog(example.read_text(encoding="utf-8"))
    missing = [key for key in order if not helps[key].strip()]
    assert missing == []
    assert groups["MYSQL_HOST"] == "Заполнить с нуля"
    assert "Timeweb" in helps["MYSQL_HOST"]
    assert "OBS" in helps["STK_OBS_PASSWORD"]
    assert "STK_PLATFORM_URL" in order
    assert "CS2_RCON_PASSWORD" in order


def test_rejects_bad_keys(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env = _isolate_env(tmp_path, monkeypatch)
    env.write_text("OK=1\n", encoding="utf-8")
    with pytest.raises(ValueError):
        manage_env.upsert_env({"not valid": "x"})
    with pytest.raises(manage_env.EnvFileError):
        manage_env.import_env("no-equals-here\n")
