"""F10: broadcast stack refuses MYSQL_HOST=mysql."""

from __future__ import annotations

import pytest

from app.infrastructure.persistence.db import assert_broadcast_mysql_host


def test_dev_allows_mysql_service_host(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("STK_BROADCAST", raising=False)
    monkeypatch.setenv("MYSQL_HOST", "mysql")
    assert_broadcast_mysql_host()


def test_broadcast_refuses_mysql_service_host(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("STK_BROADCAST", "1")
    monkeypatch.setenv("MYSQL_HOST", "mysql")
    with pytest.raises(RuntimeError, match="MYSQL_HOST=mysql"):
        assert_broadcast_mysql_host()


def test_broadcast_allows_timeweb_host(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("STK_BROADCAST", "1")
    monkeypatch.setenv("MYSQL_HOST", "example.twc1.net")
    assert_broadcast_mysql_host()
