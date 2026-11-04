"""Shared WebSocket loop helpers — cancel leftover tasks so they do not leak."""

from __future__ import annotations

import asyncio
from collections.abc import Iterable
from typing import Any


async def cancel_pending_tasks(pending: Iterable[asyncio.Task[Any]]) -> None:
    tasks = [t for t in pending if not t.done()]
    if not tasks:
        return
    for task in tasks:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
