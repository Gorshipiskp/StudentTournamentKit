"""Unit tests: CreateTournamentDraft + outbox marking (in-memory UoW)."""

from __future__ import annotations

from datetime import UTC, datetime

from app.application.commands.create_tournament_draft import create_tournament_draft
from app.domain.shared.outbox import OutboxMessage
from app.domain.tournament.events import TOURNAMENT_DRAFT_CREATED
from app.infrastructure.outbox.dispatcher import drain_outbox, dispatch_pending
from tests.fakes import InMemoryUnitOfWork


def test_create_tournament_draft_writes_aggregate_and_outbox() -> None:
    uow = InMemoryUnitOfWork()
    result = create_tournament_draft(uow, correlation_id="corr-test-1")

    assert uow.committed is True
    assert result["event_type"] == TOURNAMENT_DRAFT_CREATED
    assert result["tournament_id"] in uow.tournaments.items
    outbox = uow.outbox.items[result["outbox_id"]]
    assert outbox.correlation_id == "corr-test-1"
    assert outbox.aggregate_id == result["tournament_id"]
    assert outbox.processed_at is None


def test_outbox_mark_processed_idempotent() -> None:
    uow = InMemoryUnitOfWork()
    result = create_tournament_draft(uow, correlation_id="corr-2")
    message_id = result["outbox_id"]

    uow.outbox.mark_processed(message_id, when=datetime.now(UTC))
    first = uow.outbox.items[message_id].processed_at
    uow.outbox.mark_processed(message_id, when=datetime.now(UTC))
    assert uow.outbox.items[message_id].processed_at == first
    assert uow.outbox.list_unprocessed() == []


def test_drain_poison_message_does_not_block_next() -> None:
    uow = InMemoryUnitOfWork()
    uow.outbox.add(
        OutboxMessage(
            id="poison",
            event_type="poison",
            aggregate_type="match",
            aggregate_id="m1",
            payload={},
        )
    )
    uow.outbox.add(
        OutboxMessage(
            id="ok",
            event_type="ok",
            aggregate_type="match",
            aggregate_id="m1",
            payload={},
        )
    )
    seen: list[str] = []

    def handler(msg: OutboxMessage) -> None:
        seen.append(msg.id)
        if msg.id == "poison":
            raise RuntimeError("boom")

    n, _dirty = drain_outbox(uow, handler=handler)
    assert n == 1
    assert seen == ["poison", "ok"]
    assert [m.id for m in uow.outbox.list_unprocessed()] == ["poison"]

    n, _dirty = drain_outbox(uow, handler=handler)
    n, _dirty = drain_outbox(uow, handler=handler)
    assert n == 1
    assert uow.outbox.list_unprocessed() == []


def test_outbox_retries_a_one_off_failure() -> None:
    uow = InMemoryUnitOfWork()
    uow.outbox.add(
        OutboxMessage(
            id="blip",
            event_type="overlay.updated",
            aggregate_type="match",
            aggregate_id="m1",
            payload={},
        )
    )
    calls = {"n": 0}

    def handler(msg: OutboxMessage) -> None:
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("blip")

    assert drain_outbox(uow, handler=handler) == (0, True)
    assert len(uow.outbox.list_unprocessed()) == 1
    assert drain_outbox(uow, handler=handler) == (1, True)
    assert uow.outbox.list_unprocessed() == []
    assert calls["n"] == 2
    assert uow.outbox.items["blip"].attempts == 1


def test_attempt_count_is_on_the_row_not_in_the_process() -> None:
    uow = InMemoryUnitOfWork()
    uow.outbox.add(
        OutboxMessage(
            id="poison",
            event_type="poison",
            aggregate_type="match",
            aggregate_id="m1",
            payload={},
            attempts=2,
        )
    )

    def handler(_msg: OutboxMessage) -> None:
        raise RuntimeError("boom")

    assert drain_outbox(uow, handler=handler) == (1, True)
    row = uow.outbox.items["poison"]
    assert row.attempts == 3
    assert row.processed_at is not None
    assert uow.outbox.list_unprocessed() == []


def test_empty_queue_does_not_need_a_write() -> None:
    uow = InMemoryUnitOfWork()
    assert drain_outbox(uow, handler=lambda _msg: None) == (0, False)


def test_dispatch_pending_never_raises_when_db_down(monkeypatch) -> None:
    class Boom:
        def __init__(self, *args, **kwargs) -> None:
            raise RuntimeError("db down")

    monkeypatch.setattr(
        "app.infrastructure.outbox.dispatcher.SqlAlchemyUnitOfWork",
        Boom,
    )
    assert dispatch_pending() == 0
