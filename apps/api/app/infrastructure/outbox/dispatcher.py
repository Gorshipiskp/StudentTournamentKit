"""After-commit outbox dispatcher (in-process, single replica)."""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import UTC, datetime

from app.application.unit_of_work import UnitOfWork
from app.domain.match.messages import (
    JUDGE_NOTIFY_EVENTS,
    PROTOCOL_VERSION,
    TYPE_MATCH_STATUS,
)
from app.domain.overlay.entities import OVERLAY_UPDATED
from app.domain.production.entities import PRODUCTION_DESIRED_CHANGED
from app.domain.shared.outbox import OutboxMessage
from app.infrastructure.persistence.unit_of_work import SqlAlchemyUnitOfWork

logger = logging.getLogger("stk.outbox")

# A handler that fails once (a blip) is tried again on the next pass.
# After this many failures the message is marked done so one bad row
# cannot sit at the head of the queue forever.
_HANDLER_TRIES = 3


def handle_outbox_message(message: OutboxMessage) -> None:
    """Side-effect handler — overlay/agent/judge WS fanout + structured log."""
    logger.info(
        "outbox_handled event_type=%s aggregate=%s/%s correlation_id=%s",
        message.event_type,
        message.aggregate_type,
        message.aggregate_id,
        message.correlation_id,
    )
    if message.event_type == OVERLAY_UPDATED:
        # Late import so tests can swap hub singleton.
        from app.infrastructure.realtime.overlay_hub import overlay_hub as hub

        payload = message.payload.get("message")
        if isinstance(payload, dict):
            hub.publish(message.aggregate_id, payload)
        else:
            logger.warning(
                "overlay.updated missing message payload aggregate_id=%s",
                message.aggregate_id,
            )
    elif message.event_type == PRODUCTION_DESIRED_CHANGED:
        from app.infrastructure.realtime.agent_hub import agent_hub as hub

        payload = message.payload.get("message")
        if isinstance(payload, dict):
            hub.publish(message.aggregate_id, payload)
        else:
            logger.warning(
                "production.desired_changed missing message payload aggregate_id=%s",
                message.aggregate_id,
            )
    elif message.event_type in JUDGE_NOTIFY_EVENTS:
        from app.infrastructure.realtime.judge_hub import judge_hub as hub

        match_body = message.payload.get("match")
        if not isinstance(match_body, dict):
            match_body = {
                "id": message.aggregate_id,
                "review_status": message.payload.get("review_status"),
                "review_resolution": message.payload.get("review_resolution"),
                "status": message.payload.get("match_status"),
                "version": message.payload.get("version"),
            }
        hub.publish(
            message.aggregate_id,
            {
                "protocol": PROTOCOL_VERSION,
                "type": TYPE_MATCH_STATUS,
                "match_id": message.aggregate_id,
                "reason": message.event_type,
                "match": match_body,
            },
        )


def drain_outbox(
    uow: UnitOfWork,
    *,
    now: datetime | None = None,
    limit: int = 100,
    handler: Callable[[OutboxMessage], None] | None = None,
) -> tuple[int, bool]:
    """Run pending handlers.

    A one-off failure stays in the queue for the next pass.
    A message that fails every time is marked done after a few tries,
    so later messages still go out.

    The bool is true when a row changed and must be committed, including
    a failed attempt that is not done yet.
    """
    run = handler or handle_outbox_message
    pending = uow.outbox.list_unprocessed(limit=limit)
    when = now or datetime.now(UTC)
    processed = 0
    dirty = False
    for message in pending:
        try:
            run(message)
        except Exception:
            tries = message.attempts + 1
            message.attempts = tries
            uow.outbox.record_attempt(message.id, tries)
            dirty = True
            logger.exception(
                "outbox_handler_failed id=%s type=%s try=%s",
                message.id,
                message.event_type,
                tries,
            )
            if tries < _HANDLER_TRIES:
                continue
            logger.error(
                "outbox_gave_up id=%s type=%s",
                message.id,
                message.event_type,
            )
        uow.outbox.mark_processed(message.id, when=when)
        dirty = True
        processed += 1
    return processed, dirty


def dispatch_pending(*, limit: int = 100) -> int:
    """Process unprocessed outbox rows. Never raises — HTTP already committed."""
    try:
        with SqlAlchemyUnitOfWork() as uow:
            processed, dirty = drain_outbox(uow, limit=limit)
            if dirty:
                uow.commit()
            return processed
    except Exception:
        logger.exception("outbox_dispatch_failed")
        return 0
