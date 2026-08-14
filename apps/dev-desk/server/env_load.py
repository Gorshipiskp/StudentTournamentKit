"""Load root .env into os.environ without logging values."""

from __future__ import annotations

import os
from pathlib import Path


def repo_root() -> Path:
    # apps/dev-desk/server/env_load.py -> parents[3] = repo root
    return Path(__file__).resolve().parents[3]


def load_root_dotenv(*, override: bool = False) -> Path | None:
    path = repo_root() / ".env"
    if not path.is_file():
        return None
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        eq = line.find("=")
        if eq < 1:
            continue
        name = line[:eq].strip()
        value = line[eq + 1 :].strip()
        if (value.startswith('"') and value.endswith('"')) or (
            value.startswith("'") and value.endswith("'")
        ):
            value = value[1:-1]
        if not override and name in os.environ:
            continue
        os.environ[name] = value
    return path
