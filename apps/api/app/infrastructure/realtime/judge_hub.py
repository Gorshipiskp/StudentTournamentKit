"""In-memory match.status hub for judge UI (single replica, A9)."""

from __future__ import annotations

import asyncio
import logging
from collections import defaultdict
from typing import Any

from starlette.websockets import WebSocket

from app.infrastructure.realtime.fanout import PENDING_LIMIT, offer

logger = logging.getLogger("stk.judge_hub")


class JudgeHub:
    """Fan-out match.status to judge panel subscribers."""

    def __init__(self) -> None:
        self._rooms: dict[str, set[WebSocket]] = defaultdict(set)
        self._queues: dict[str, list[asyncio.Queue[dict[str, Any]]]] = defaultdict(list)
        self._lock = asyncio.Lock()
        self._loop: asyncio.AbstractEventLoop | None = None

    async def connect(
        self, match_id: str, websocket: WebSocket
    ) -> asyncio.Queue[dict[str, Any]]:
        await websocket.accept()
        self._loop = asyncio.get_running_loop()
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=PENDING_LIMIT)
        async with self._lock:
            self._rooms[match_id].add(websocket)
            self._queues[match_id].append(queue)
        return queue

    async def disconnect(
        self,
        match_id: str,
        websocket: WebSocket,
        queue: asyncio.Queue[dict[str, Any]],
    ) -> None:
        async with self._lock:
            self._rooms[match_id].discard(websocket)
            queues = self._queues.get(match_id, [])
            if queue in queues:
                queues.remove(queue)
            if not self._rooms[match_id]:
                self._rooms.pop(match_id, None)
            if not self._queues.get(match_id):
                self._queues.pop(match_id, None)

    def publish(self, match_id: str, message: dict[str, Any]) -> int:
        queues = list(self._queues.get(match_id, []))
        delivered = 0
        for queue in queues:
            if offer(queue, message, loop=self._loop):
                delivered += 1
            else:
                logger.warning("judge_hub_publish_failed match_id=%s", match_id)
        logger.info(
            "judge_hub_publish match_id=%s reason=%s subscribers=%s",
            match_id,
            message.get("reason"),
            delivered,
        )
        return delivered

    def reset(self) -> None:
        self._rooms.clear()
        self._queues.clear()


judge_hub = JudgeHub()
