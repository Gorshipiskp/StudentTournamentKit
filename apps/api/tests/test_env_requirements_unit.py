from __future__ import annotations

import pytest

from app.infrastructure.env_bootstrap import (
    EnvBootError,
    assert_required_env,
    missing_required_env,
    required_boot_keys,
)
from app.infrastructure.env_file import FILL_FROM_SCRATCH_SECTION, optional_fill_keys


def test_required_keys_match_fill_block_minus_optional() -> None:
    keys = required_boot_keys()
    assert "MYSQL_HOST" in keys
    assert "MYSQL_PASSWORD" in keys
    assert "CS2_WEBHOOK_SECRET" in keys
    assert "STK_ORGANIZER_PASSWORD" in keys
    assert optional_fill_keys().isdisjoint(keys)
    assert "CS2_INSTALL_DIR" not in keys
    assert "STEAM_WEB_API_KEY" not in keys


def test_missing_host_blocks_strict_boot(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("STK_RELAX_ENV", "0")
    for key in required_boot_keys():
        if key != "MYSQL_HOST":
            monkeypatch.setenv(key, "filled")
    monkeypatch.setenv("MYSQL_SSL", "0")
    monkeypatch.delenv("MYSQL_HOST", raising=False)
    monkeypatch.delenv("MYSQL_SSL_CA", raising=False)
    missing = missing_required_env()
    assert "MYSQL_HOST" in missing
    with pytest.raises(EnvBootError) as exc:
        assert_required_env()
    assert "MYSQL_HOST" in exc.value.missing


def test_remote_ssl_requires_ca(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("STK_RELAX_ENV", "0")
    for key in required_boot_keys():
        monkeypatch.setenv(key, "filled")
    monkeypatch.setenv("MYSQL_SSL", "1")
    monkeypatch.setenv("MYSQL_HOST", "db.example.twc1.net")
    monkeypatch.delenv("MYSQL_SSL_CA", raising=False)
    missing = missing_required_env()
    assert "MYSQL_SSL_CA" in missing


def test_relax_skips_assert(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("STK_RELAX_ENV", "1")
    monkeypatch.delenv("MYSQL_HOST", raising=False)
    assert_required_env()


def test_fill_section_constant_matches_example() -> None:
    from pathlib import Path

    example = Path(__file__).resolve().parents[3] / ".env.example"
    text = example.read_text(encoding="utf-8")
    assert f"# --- {FILL_FROM_SCRATCH_SECTION} ---" in text
