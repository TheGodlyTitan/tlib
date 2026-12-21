from __future__ import annotations
from typing import TYPE_CHECKING
import contextlib
import logging

import pytest

from tests.fakes import FakeAPI

from api.maintenance import TransactionFlushJob
from api.economy import (
    TransactionService,
    TransactionBuffer,
    EconomyConfig,
)
from database.repositories import PaymentHistoryRepository
from lib.enums import (
    PaymentType,
    Currency,
)

if TYPE_CHECKING:
    from typing import (
        AsyncGenerator,
        Callable,
        Any,
    )
    from database.types import AsyncSession


LOGGER = "api.maintenance.jobs.transaction_flush"

PLAYER = 500_001


class ExplodingAPI(FakeAPI):
    """An API that cannot open a service, for a dead database."""

    @contextlib.asynccontextmanager
    async def get_service(self, cls, **kwargs) -> AsyncGenerator:
        raise RuntimeError("database is on fire")
        yield  # pragma: no cover - unreachable, keeps this a generator


# ── Fixtures ──────────────────────────────────────────────────────────────────

def build_config(**overrides) -> EconomyConfig:
    """
    Build an `EconomyConfig`, overriding the fields a test names.

    Parameters
    ----------
    **overrides
        Field values merged over the defaults.

    Returns
    -------
    `EconomyConfig`
        The validated config.
    """
    fields: dict[str, Any] = {
        "flush_seconds": 1.0,
        "max_batch":     5_000,
        "max_entries":   100_000,
    }
    return EconomyConfig.model_validate(fields | overrides)


@pytest.fixture
def payments(session: AsyncSession) -> PaymentHistoryRepository:
    """A `PaymentHistoryRepository` over the test session, for reading back."""
    return PaymentHistoryRepository(session)


@pytest.fixture
def buffer() -> TransactionBuffer:
    """A buffer of this test's own, so nothing else can fill it."""
    return TransactionBuffer()


@pytest.fixture
def transactions(
    session: AsyncSession,
    buffer:  TransactionBuffer,
) -> TransactionService:
    """A service on the same buffer the job drains."""
    return TransactionService(session, buffer=buffer)


@pytest.fixture
def credit(
    transactions: TransactionService,
    session:      AsyncSession,
) -> Callable[..., Any]:
    """
    Buffer one credit, so a flush has something to write.

    A reward rather than a transfer, because the job does not care
    which direction an entry came from and one entry per call makes a
    count easy to read. The commit is what releases the entry:
    `TransactionService` stages it until the movement it describes is
    committed.
    """
    async def pay(amount: int = 10) -> None:
        await transactions.system_to_player(
            PLAYER,
            type     = PaymentType.DRAW_REWARD,
            currency = Currency.COIN,
            amount   = amount,
            balance  = amount,
        )
        await session.commit()
    return pay


def make_job(
    session: AsyncSession,
    buffer:  TransactionBuffer,
    *,
    api:     type[FakeAPI] = FakeAPI,
    **overrides,
) -> TransactionFlushJob:
    """
    Build a job over the test's own session and buffer.

    Nothing starts a loop: a job is a plain object, and `JobRunner` is
    what puts one on a clock. Every test here drives `run`, `drain` or
    `flush` directly, which is why all three are public.

    Parameters
    ----------
    session : `AsyncSession`
        The test session the job's services run on.
    buffer : `TransactionBuffer`
        The buffer to drain.
    api : `type[FakeAPI]`
        The stand-in to build, for a test that wants the failing one.
    **overrides
        Config fields to override.

    Returns
    -------
    `TransactionFlushJob`
        The job.
    """
    return TransactionFlushJob(
        api(session, config=None).economy,
        build_config(**overrides),
        buffer,
    )


@pytest.fixture
def job(
    session: AsyncSession,
    buffer:  TransactionBuffer,
) -> TransactionFlushJob:
    """A job on the shipped config, driven by hand."""
    return make_job(session, buffer)


# ── Flushing ──────────────────────────────────────────────────────────────────

async def test_a_flush_writes_what_was_buffered(
    job:      TransactionFlushJob,
    payments: PaymentHistoryRepository,
    credit:   Callable[..., Any],
) -> None:
    await credit()
    await credit()

    assert await job.flush() == 2
    assert len(await payments.get_history()) == 2


async def test_a_flush_with_nothing_buffered_writes_nothing(
    job: TransactionFlushJob,
) -> None:
    assert await job.flush() == 0


async def test_a_firing_writes_at_most_one_batch(
    session:  AsyncSession,
    buffer:   TransactionBuffer,
    payments: PaymentHistoryRepository,
    credit:   Callable[..., Any],
) -> None:
    """
    A backlog is written across intervals, not in one statement.

    `max_batch` is what keeps a flush that has fallen behind from
    holding the table for however long the whole backlog takes.
    """
    job = make_job(session, buffer, max_batch=2, max_entries=10)
    for _ in range(3):
        await credit()

    await job.run()

    assert buffer.pending == 1
    assert len(await payments.get_history()) == 2


async def test_a_backlog_after_a_flush_is_reported(
    session: AsyncSession,
    buffer:  TransactionBuffer,
    credit:  Callable[..., Any],
    caplog:  pytest.LogCaptureFixture,
) -> None:
    # The figure that says `max_batch` is too low for the rate, which
    # is otherwise invisible until the buffer starts dropping entries.
    job = make_job(session, buffer, max_batch=1, max_entries=10)
    await credit()
    await credit()

    with caplog.at_level(logging.WARNING, logger=LOGGER):
        await job.run()

    assert "still holds 1 entries" in caplog.text


async def test_draining_writes_everything_left(
    session:  AsyncSession,
    buffer:   TransactionBuffer,
    payments: PaymentHistoryRepository,
    credit:   Callable[..., Any],
) -> None:
    """
    A clean shutdown is the one crash the buffer can be saved from.

    The entries are not in the transaction that moved the balance, so
    a restart that dropped them would leave balances that moved with
    no log row to say so. The drain ignores `max_batch` for that
    reason: there is no next interval to write the rest.
    """
    job = make_job(session, buffer, max_batch=1, max_entries=10)
    await credit()
    await credit()

    await job.drain()

    assert buffer.is_empty
    assert len(await payments.get_history()) == 2


# ── Failures ──────────────────────────────────────────────────────────────────

async def test_a_failed_flush_is_reported_rather_than_raised(
    session: AsyncSession,
    buffer:  TransactionBuffer,
    credit:  Callable[..., Any],
    caplog:  pytest.LogCaptureFixture,
) -> None:
    # An uncaught exception would kill the runner's loop, and the
    # entries would then sit in memory for the life of the process.
    job = make_job(session, buffer, api=ExplodingAPI)
    await credit()

    with caplog.at_level(logging.ERROR, logger=LOGGER):
        await job.run()

    assert "flush failed" in caplog.text
    assert buffer.pending == 1
