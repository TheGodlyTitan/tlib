from __future__ import annotations
from typing import TYPE_CHECKING
import logging

from api.economy import (
    TransactionBuffer,
    transaction_buffer,
    configure_buffer,
)


if TYPE_CHECKING:
    import pytest
    from typing import Callable
    from api.economy import TransactionEntry


LOGGER = "api.economy.buffer"


# ── Buffering ─────────────────────────────────────────────────────────────────

def test_a_new_buffer_is_empty(buffer: TransactionBuffer) -> None:
    assert buffer.pending == 0
    assert buffer.is_empty


def test_added_entries_are_pending(
    buffer:     TransactionBuffer,
    make_entry: Callable[..., TransactionEntry],
) -> None:
    buffer.add(make_entry(), make_entry())

    assert buffer.pending == 2
    assert buffer.stats.buffered == 2


def test_draining_returns_the_entries_oldest_first(
    buffer:     TransactionBuffer,
    make_entry: Callable[..., TransactionEntry],
) -> None:
    buffer.add(make_entry(amount=1), make_entry(amount=2))

    drained = buffer.drain()

    assert [entry.amount for entry in drained] == [1, 2]


def test_draining_empties_the_buffer(
    buffer:     TransactionBuffer,
    make_entry: Callable[..., TransactionEntry],
) -> None:
    buffer.add(make_entry())

    buffer.drain()

    assert buffer.is_empty


def test_draining_an_empty_buffer_returns_nothing(
    buffer: TransactionBuffer,
) -> None:
    assert buffer.drain() == []


# ── Bounded Batches ───────────────────────────────────────────────────────────

def test_a_limited_drain_takes_the_oldest_entries_only(
    buffer:     TransactionBuffer,
    make_entry: Callable[..., TransactionEntry],
) -> None:
    """
    One flush writes a bounded batch.

    A backlog is written across several intervals rather than in one
    statement holding the table for as long as it takes, so the drain
    has to leave the rest in place and in order.
    """
    buffer.add(*(make_entry(amount=n) for n in (1, 2, 3, 4)))

    drained = buffer.drain(limit=2)

    assert [entry.amount for entry in drained] == [1, 2]
    assert [entry.amount for entry in buffer.drain()] == [3, 4]


def test_a_limit_above_what_is_buffered_takes_everything(
    buffer:     TransactionBuffer,
    make_entry: Callable[..., TransactionEntry],
) -> None:
    buffer.add(make_entry())

    assert len(buffer.drain(limit=500)) == 1


# ── Restoring ─────────────────────────────────────────────────────────────────

def test_restored_entries_go_ahead_of_what_arrived_since(
    buffer:     TransactionBuffer,
    make_entry: Callable[..., TransactionEntry],
) -> None:
    # A failed flush hands its entries back, and they are older than
    # whatever landed while the write was in flight.
    buffer.add(make_entry(amount=1))
    failed = buffer.drain()
    buffer.add(make_entry(amount=2))

    buffer.restore(failed)

    assert [entry.amount for entry in buffer.drain()] == [1, 2]


# ── The Memory Bound ──────────────────────────────────────────────────────────

def test_a_full_buffer_drops_its_oldest_entries(
    make_entry: Callable[..., TransactionEntry],
) -> None:
    buffer = TransactionBuffer(max_entries=2)

    buffer.add(*(make_entry(amount=n) for n in (1, 2, 3)))

    assert [entry.amount for entry in buffer.drain()] == [2, 3]


def test_dropped_entries_are_counted(
    make_entry: Callable[..., TransactionEntry],
) -> None:
    buffer = TransactionBuffer(max_entries=1)

    buffer.add(make_entry(), make_entry(), make_entry())

    assert buffer.stats.dropped == 2
    assert buffer.stats.buffered == 3


def test_a_drop_is_logged_as_an_error(
    make_entry: Callable[..., TransactionEntry],
    caplog:     pytest.LogCaptureFixture,
) -> None:
    # A dropped entry is a `payment_history` row that will never
    # exist, against a balance that already moved.
    buffer = TransactionBuffer(max_entries=1)

    with caplog.at_level(logging.ERROR, logger=LOGGER):
        buffer.add(make_entry(), make_entry())

    assert "dropped" in caplog.text


def test_restoring_past_the_bound_drops_the_oldest(
    make_entry: Callable[..., TransactionEntry],
) -> None:
    buffer = TransactionBuffer(max_entries=2)
    buffer.add(make_entry(amount=3))

    buffer.restore([make_entry(amount=1), make_entry(amount=2)])

    assert [entry.amount for entry in buffer.drain()] == [2, 3]


def test_configuring_a_lower_bound_trims_what_is_buffered(
    buffer:     TransactionBuffer,
    make_entry: Callable[..., TransactionEntry],
) -> None:
    buffer.add(*(make_entry(amount=n) for n in (1, 2, 3)))

    buffer.configure(max_entries=1)

    assert buffer.max_entries == 1
    assert [entry.amount for entry in buffer.drain()] == [3]


# ── Clearing ──────────────────────────────────────────────────────────────────

def test_clearing_forgets_the_entries_and_the_counts(
    buffer:     TransactionBuffer,
    make_entry: Callable[..., TransactionEntry],
) -> None:
    buffer.add(make_entry())

    buffer.clear()

    assert buffer.is_empty
    assert buffer.stats.buffered == 0


# ── The Shared Buffer ─────────────────────────────────────────────────────────

def test_the_shared_buffer_is_one_object() -> None:
    # Every service appends to this one, which is what lets one task
    # write what the draw, the payment and the shop all produced.
    assert transaction_buffer() is transaction_buffer()


def test_configuring_bounds_the_shared_buffer_in_place(
    make_entry: Callable[..., TransactionEntry],
) -> None:
    """
    Startup must not replace the shared buffer.

    A replacement would discard whatever had already been handed over,
    and a discarded entry is a row that will never be written.
    """
    shared = transaction_buffer()
    shared.add(make_entry())

    configured = configure_buffer(max_entries=10)

    assert configured is shared
    assert configured.max_entries == 10
    assert configured.pending == 1
