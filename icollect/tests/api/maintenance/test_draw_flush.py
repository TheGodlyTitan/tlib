from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import (
    datetime,
    UTC,
)
from types import SimpleNamespace
import contextlib
import logging
import uuid

import pytest

from tests.fakes import FakeAPI, api_sections

from database.repositories import DrawHistoryRepository
from api.maintenance import DrawFlushJob
from api.draw import (
    DrawBuffer,
    DrawEntry,
)

from tests.bot.cogs.draw.conftest import (
    build_leveling_config,
    build_config,
)

if TYPE_CHECKING:
    from typing import (
        AsyncGenerator,
        Callable,
    )
    from database.types import AsyncSession


LOGGER = "api.maintenance.jobs.draw_flush"

PLAYER = 710_001


# The job holds one bound provider, and the provider reads two config
# sections: the draw rules, and the leveling one for the unlock curve
# `DrawService` declares in code.
#
# No catalog and no pools. The provider hands both to `DrawService`,
# and a flush touches neither: `draw_history` holds no foreign keys,
# so writing a row needs no catalog to resolve a print against. A
# suite that built one would be pinning the roller's dependencies
# from the job that writes down what it already decided.

def build_api(
    session: AsyncSession,
    *,
    cls:     type[FakeAPI] = FakeAPI,
) -> FakeAPI:
    """
    An API whose draw provider runs on the test's own session.

    Parameters
    ----------
    session : `AsyncSession`
        The session every service is constructed over.
    cls : `type[FakeAPI]`
        The stand-in to build, for a test that wants the failing one.

    Returns
    -------
    `FakeAPI`
        The API.
    """
    return cls(
        session,
        config = SimpleNamespace(
            api = api_sections(
                draw     = build_config(),
                leveling = build_leveling_config(),
            ),
        ),
    )


class ExplodingAPI(FakeAPI):
    """An API that cannot open a service, for a dead database."""

    @contextlib.asynccontextmanager
    async def get_service(self, cls, **kwargs) -> AsyncGenerator:
        raise RuntimeError("database is on fire")
        yield  # pragma: no cover - unreachable, keeps this a generator


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def own_buffer() -> DrawBuffer:
    """A buffer of this test's own, so nothing else can fill it."""
    return DrawBuffer()


@pytest.fixture
def history(session: AsyncSession) -> DrawHistoryRepository:
    """A `DrawHistoryRepository` over the test session, for reading back."""
    return DrawHistoryRepository(session)


@pytest.fixture
def buffer_draw(own_buffer: DrawBuffer) -> Callable[..., None]:
    """
    Buffer one entry, so a flush has something to write.

    Built directly rather than by drawing: `draw_history` holds no
    foreign keys, so a row needs neither a player nor a catalog, and
    the job does not care which service put the entry there.
    """
    def buffer(print_id: str = "core-1") -> None:
        own_buffer.add(
            DrawEntry(
                player_id = PLAYER,
                print_id  = print_id,
                card_id   = print_id,
                copy_id   = uuid.uuid4(),
                pool_id   = "drawpool",
                odds      = 0.25,
                was_pity  = False,
                drawn_at  = datetime.now(UTC),
            ),
        )
    return buffer


def make_job(
    session:    AsyncSession,
    own_buffer: DrawBuffer,
    *,
    cls:        type[FakeAPI] = FakeAPI,
) -> DrawFlushJob:
    """
    Build a job over the test's own session and buffer.

    Nothing starts a loop: a job is a plain object, and `JobRunner` is
    what puts one on a clock. Every test here drives `run`, `drain` or
    `flush` directly, which is why all three are public.

    Parameters
    ----------
    session : `AsyncSession`
        The test session the job's services run on.
    own_buffer : `DrawBuffer`
        The buffer to drain.
    cls : `type[FakeAPI]`
        The stand-in to build, for a test that wants the failing one.

    Returns
    -------
    `DrawFlushJob`
        The job.
    """
    return DrawFlushJob(
        build_api(session, cls=cls).draw,
        own_buffer,
    )


@pytest.fixture
def job(
    session:    AsyncSession,
    own_buffer: DrawBuffer,
) -> DrawFlushJob:
    """A job over the shipped rules, driven by hand."""
    return make_job(session, own_buffer)


# ── Flushing ──────────────────────────────────────────────────────────────────

async def test_a_flush_writes_what_was_buffered(
    job:         DrawFlushJob,
    history:     DrawHistoryRepository,
    buffer_draw: Callable[..., None],
) -> None:
    buffer_draw("core-1")
    buffer_draw("core-2")

    assert await job.flush() == 2
    assert len(await history.get_history()) == 2


async def test_a_flush_with_nothing_buffered_writes_nothing(
    job:     DrawFlushJob,
    history: DrawHistoryRepository,
) -> None:
    assert await job.flush() == 0
    assert await history.get_all() == []


async def test_a_flush_removes_what_it_wrote(
    job:         DrawFlushJob,
    own_buffer:  DrawBuffer,
    buffer_draw: Callable[..., None],
) -> None:
    buffer_draw()

    await job.flush()

    assert own_buffer.is_empty


async def test_a_firing_writes_the_whole_backlog(
    job:         DrawFlushJob,
    own_buffer:  DrawBuffer,
    history:     DrawHistoryRepository,
    buffer_draw: Callable[..., None],
) -> None:
    # No batch ceiling here, unlike `TransactionFlushJob`: a draw is
    # cooldown limited, so an interval's backlog fits one statement.
    for index in range(3):
        buffer_draw(f"core-{index}")

    await job.run()

    assert own_buffer.is_empty
    assert len(await history.get_history()) == 3


# ── Shutdown ──────────────────────────────────────────────────────────────────

async def test_draining_writes_everything_left(
    job:         DrawFlushJob,
    own_buffer:  DrawBuffer,
    history:     DrawHistoryRepository,
    buffer_draw: Callable[..., None],
) -> None:
    """
    A clean shutdown is the one crash the buffer can be saved from.

    The copies these entries describe are already committed, so a
    restart that dropped them would leave cards nothing says the
    origin of.
    """
    buffer_draw("core-1")
    buffer_draw("core-2")

    await job.drain()

    assert own_buffer.is_empty
    assert len(await history.get_history()) == 2


# ── Failures ──────────────────────────────────────────────────────────────────

async def test_a_failed_flush_is_reported_rather_than_raised(
    session:     AsyncSession,
    own_buffer:  DrawBuffer,
    buffer_draw: Callable[..., None],
    caplog:      pytest.LogCaptureFixture,
) -> None:
    # An uncaught exception would kill the runner's loop, and the
    # entries would then sit in memory for the life of the process.
    job = make_job(session, own_buffer, cls=ExplodingAPI)
    buffer_draw()

    with caplog.at_level(logging.ERROR, logger=LOGGER):
        await job.run()

    assert "flush failed" in caplog.text
    assert own_buffer.pending == 1
