"""Log file lands under STK_LOG_DIR and does not raise if the disk is fine."""

from __future__ import annotations

import os
from pathlib import Path

from app.infrastructure.logging_file import attach_log_file


def test_attach_log_file_writes(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("STK_LOG_DIR", str(tmp_path))
    # module guard is process-wide; this test is the first attach in the process
    path = attach_log_file("api-test")
    assert path is not None
    assert path == tmp_path / "api-test.log"
    assert path.is_file()
    text = path.read_text(encoding="utf-8")
    assert "log file" in text
    assert os.environ["STK_LOG_DIR"] == str(tmp_path)
