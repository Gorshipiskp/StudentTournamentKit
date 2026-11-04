"""Unit: cancel leftover WebSocket wait tasks."""

from __future__ import annotations

import asyncio

from app.infrastructure.realtime.ws_wait import cancel_pending_tasks


def test_cancel_pending_tasks_stops_hanging_task() -> None:
    async def main() -> None:
        async def hang() -> None:
            await asyncio.sleep(60)

        task = asyncio.create_task(hang())
        await cancel_pending_tasks({task})
        assert task.done()

    asyncio.run(main())


def test_cancel_pending_tasks_empty() -> None:
    async def main() -> None:
        await cancel_pending_tasks([])
        await cancel_pending_tasks(set())

    asyncio.run(main())
