"""Hand a message to one subscriber without letting the queue grow forever.

Latest state wins: when the queue is full, the oldest message is dropped.
A call from a request thread is handed to the socket loop, so the queue
is not touched from two threads at once.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

logger = logging.getLogger("stk.fanout")

PENDING_LIMIT = 32


def offer(
    queue: Any,
    message: dict[str, Any],
    *,
    loop: asyncio.AbstractEventLoop | None = None,
) -> bool:
    try:
        running = asyncio.get_running_loop()
    except RuntimeError:
        running = None
    if loop is not None and running is not loop:
        try:
            loop.call_soon_threadsafe(_put_latest, queue, message)
        except RuntimeError:
            return False
        return True
    return _put_latest(queue, message)


def _put_latest(queue: Any, message: dict[str, Any]) -> bool:
    try:
        queue.put_nowait(message)
        return True
    except asyncio.QueueFull:
        try:
            queue.get_nowait()
        except asyncio.QueueEmpty:
            return False
        try:
            queue.put_nowait(message)
            return True
        except asyncio.QueueFull:
            return False
    except Exception:
        logger.exception("fanout_put_failed")
        return False
