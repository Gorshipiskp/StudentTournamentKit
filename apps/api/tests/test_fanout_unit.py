"""A stuck subscriber must not keep every old picture in memory."""

from __future__ import annotations

import asyncio

from app.infrastructure.realtime.fanout import offer


def test_full_queue_keeps_the_latest_message() -> None:
    queue: asyncio.Queue[dict] = asyncio.Queue(maxsize=1)
    assert offer(queue, {"version": 1}) is True
    assert offer(queue, {"version": 2}) is True
    assert queue.get_nowait() == {"version": 2}
    assert queue.empty()
