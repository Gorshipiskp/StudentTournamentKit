"""One-shot local actions (Live CS2 script window)."""

from __future__ import annotations

import os
import re
import subprocess
from typing import Any

from server.env_load import repo_root

_MATCH_ID_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,64}$")


def launch_live_cs2(match_id: str) -> dict[str, Any]:
    mid = (match_id or "").strip()
    if not _MATCH_ID_RE.match(mid):
        raise ValueError("некорректный match ID")

    root = repo_root()
    script = root / "scripts" / "live-cs2-local.ps1"
    if not script.is_file():
        raise RuntimeError("не найден scripts/live-cs2-local.ps1")

    # New console window; do not capture secrets from child output here.
    args = [
        "powershell",
        "-NoExit",
        "-File",
        str(script),
        "-MatchId",
        mid,
    ]
    # AllowLocalDb if .env points local — script itself validates; pass flag when obvious
    host = (os.environ.get("MYSQL_HOST") or "").strip().lower()
    if host in {"127.0.0.1", "localhost"}:
        args.append("-AllowLocalDb")

    creation = 0x00000010 if os.name == "nt" else 0  # CREATE_NEW_CONSOLE
    subprocess.Popen(
        args,
        cwd=str(root),
        creationflags=creation if os.name == "nt" else 0,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        stdin=subprocess.DEVNULL,
    )
    return {
        "ok": True,
        "match_id": mid,
        "note": f"Открыто окно live-cs2-local.ps1 -MatchId {mid}",
        "command": f".\\scripts\\live-cs2-local.ps1 -MatchId {mid}",
    }
