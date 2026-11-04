"""Pytest: relax mandatory .env boot checks; integration tests set MYSQL_* themselves."""

from __future__ import annotations

import os

os.environ.setdefault("STK_RELAX_ENV", "1")
