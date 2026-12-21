from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import (
    datetime,
    timedelta,
    UTC,
)
import asyncio
import uuid

import pytest

from database.repositories import (
    DrawHistoryRepository,
    CopyRepository,
)
from api.draw import (
    DrawService,
    DrawBuffer,
    DrawEntry,
    draw_buffer,
)

if TYPE_CHECKING:
    from typing import (
        Callable,
        Any,
    )
    from collections.abc import (
        Sequence,
        Mapping,
    )
    from database.types import AsyncSession


# The buffer half of this module drives `DrawBuffer` directly, because
# its contract is about ordering and identity and a draw is a slow way
# to state either. The service half drives real draws against the real
# schema, because what the buffer is for is leaving `draw_history`
# alone without changing what a draw pays — and only a real draw can
# show that.


PLAYER = 700_001
OTHER  = 700_002


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def own_buffer() -> DrawBuffer:
    """
    A buffer of this test's own, separate from the suite's shared one.

    The unit tests below state exactly what is buffered, so they must
    not share with a service any other fixture built.
    """
    return DrawBuffer()


@pytest.fixture
def make_entry() -> Callable[..., DrawEntry]:
    """
    Build a `DrawEntry`, overriding what a test names.

    The buffer reads only `player_id`, so tests that care about
    ordering override `print_id` to tell their entries apart.
    """
    def make(**overrides) -> DrawEntry:
        fields: dict[str, Any] = {
            "player_id": PLAYER,
            "print_id":  "core-1",
            "card_id":   "core-1",
            "copy_id":   uuid.uuid4(),
            "pool_id":   "drawpool",
            "odds":      0.25,
            "was_pity":  False,
            "drawn_at":  datetime.now(UTC),
        }
        return DrawEntry(**(fields | overrides))
    return make


# ── Buffering ─────────────────────────────────────────────────────────────────

def test_add_holds_entries_in_the_order_given(
    own_buffer: DrawBuffer,
    make_entry: Callable[..., DrawEntry],
) -> None:
    first  = make_entry(print_id="core-1")
    second = make_entry(print_id="core-2")

    own_buffer.add(first, second)

    assert own_buffer.entries() == [first, second]


def test_a_new_buffer_is_empty(own_buffer: DrawBuffer) -> None:
    assert own_buffer.is_empty
    assert own_buffer.pending == 0


def test_clear_forgets_every_entry(
    own_buffer: DrawBuffer,
    make_entry: Callable[..., DrawEntry],
) -> None:
    own_buffer.add(make_entry(), make_entry())

    own_buffer.clear()

    assert own_buffer.is_empty


# ── Draining ──────────────────────────────────────────────────────────────────

def test_a_drain_returns_every_entry_oldest_first(
    own_buffer: DrawBuffer,
    make_entry: Callable[..., DrawEntry],
) -> None:
    first  = make_entry(print_id="core-1")
    second = make_entry(print_id="core-2")
    own_buffer.add(first, second)

    assert own_buffer.drain() == [first, second]


def test_a_drain_empties_the_buffer(
    own_buffer: DrawBuffer,
    make_entry: Callable[..., DrawEntry],
) -> None:
    own_buffer.add(make_entry())

    own_buffer.drain()

    assert own_buffer.is_empty


def test_a_drain_of_an_empty_buffer_returns_nothing(
    own_buffer: DrawBuffer,
) -> None:
    assert own_buffer.drain() == []


def test_a_draw_landing_after_a_drain_is_not_in_it(
    own_buffer: DrawBuffer,
    make_entry: Callable[..., DrawEntry],
) -> None:
    """
    The reason `drain` hands over and removes in one breath.

    A draw committed while a flush is writing must be buffered for the
    next flush rather than written twice.
    """
    first = make_entry(print_id="core-1")
    own_buffer.add(first)

    drained = own_buffer.drain()
    second  = make_entry(print_id="core-2")
    own_buffer.add(second)

    assert drained == [first]
    assert own_buffer.entries() == [second]


def test_restore_puts_entries_ahead_of_what_arrived_since(
    own_buffer: DrawBuffer,
    make_entry: Callable[..., DrawEntry],
) -> None:
    failed = make_entry(print_id="core-1")
    own_buffer.add(make_entry(print_id="core-2"))

    own_buffer.restore([failed])

    assert [entry.print_id for entry in own_buffer.entries()] == [
        "core-1", "core-2",
    ]


# ── Discarding ────────────────────────────────────────────────────────────────

def test_discard_removes_only_the_entries_given(
    own_buffer: DrawBuffer,
    make_entry: Callable[..., DrawEntry],
) -> None:
    rolled_back = make_entry(print_id="core-1")
    kept        = make_entry(print_id="core-2")
    own_buffer.add(rolled_back, kept)

    own_buffer.discard([rolled_back])

    assert own_buffer.entries() == [kept]


def test_discard_matches_on_identity_rather_than_equality(
    own_buffer: DrawBuffer,
) -> None:
    """
    Two draws of the same print in the same instant are equal as
    values, and dropping the wrong one would lose the log row for a
    card its player still holds.
    """
    drawn_at = datetime.now(UTC)
    copy_id  = uuid.uuid4()
    fields: dict[str, Any] = {
        "player_id": PLAYER,
        "print_id":  "core-1",
        "card_id":   "core-1",
        "copy_id":   copy_id,
        "pool_id":   "drawpool",
        "odds":      0.25,
        "was_pity":  False,
        "drawn_at":  drawn_at,
    }
    kept        = DrawEntry(**fields)
    rolled_back = DrawEntry(**fields)
    own_buffer.add(kept, rolled_back)

    own_buffer.discard([rolled_back])

    assert own_buffer.pending == 1
    assert own_buffer.entries()[0] is kept


def test_discarding_an_entry_already_flushed_does_nothing(
    own_buffer: DrawBuffer,
    make_entry: Callable[..., DrawEntry],
) -> None:
    flushed = make_entry(print_id="core-1")
    kept    = make_entry(print_id="core-2")
    own_buffer.add(kept)

    own_buffer.discard([flushed])

    assert own_buffer.entries() == [kept]


# ── Reads ─────────────────────────────────────────────────────────────────────

def test_entries_scoped_to_a_player_leaves_out_everyone_else(
    own_buffer: DrawBuffer,
    make_entry: Callable[..., DrawEntry],
) -> None:
    mine = make_entry(player_id=PLAYER)
    own_buffer.add(mine, make_entry(player_id=OTHER))

    assert own_buffer.entries(player_id=PLAYER) == [mine]


def test_entries_hands_back_a_copy_rather_than_the_backlog(
    own_buffer: DrawBuffer,
    make_entry: Callable[..., DrawEntry],
) -> None:
    own_buffer.add(make_entry())

    own_buffer.entries().clear()

    assert own_buffer.pending == 1


# ── Concurrency ───────────────────────────────────────────────────────────────

async def test_concurrent_adds_lose_nothing(
    own_buffer: DrawBuffer,
    make_entry: Callable[..., DrawEntry],
) -> None:
    """
    The claim behind the buffer having no lock.

    Nothing in `add` awaits, so coroutines that yield to the loop
    either side of it cannot interleave inside it.
    """
    async def add(index: int) -> None:
        await asyncio.sleep(0)
        own_buffer.add(make_entry(print_id=f"core-{index}"))
        await asyncio.sleep(0)

    await asyncio.gather(*(add(index) for index in range(50)))

    assert own_buffer.pending == 50
    assert len({entry.print_id for entry in own_buffer.entries()}) == 50


async def test_concurrent_drains_write_each_entry_once(
    own_buffer: DrawBuffer,
    make_entry: Callable[..., DrawEntry],
) -> None:
    own_buffer.add(*(make_entry(print_id=f"core-{i}") for i in range(50)))

    async def drain() -> list[DrawEntry]:
        await asyncio.sleep(0)
        return own_buffer.drain()

    batches = await asyncio.gather(*(drain() for _ in range(5)))
    written = [entry for batch in batches for entry in batch]

    assert len(written) == 50
    assert len({entry.print_id for entry in written}) == 50


# ── The Shared Buffer ─────────────────────────────────────────────────────────

def test_the_shared_buffer_is_one_object_for_the_process() -> None:
    assert draw_buffer() is draw_buffer()


async def test_a_service_given_no_buffer_uses_the_shared_one(
    service: DrawService,
    player,
) -> None:
    await service.draw(player.id)

    assert draw_buffer().pending == 1


# ── A Draw Is Buffered, Not Written ───────────────────────────────────────────

async def test_a_draw_buffers_its_log_entry_instead_of_writing_it(
    service: DrawService,
    buffer:  DrawBuffer,
    session: AsyncSession,
    player,
) -> None:
    result = await service.draw(player.id)

    assert buffer.pending == 1
    assert await DrawHistoryRepository(session).count_by_player(player.id) == 0
    assert buffer.entries()[0].copy_id == result.copy.id


async def test_a_buffered_draw_still_issues_its_copy(
    service: DrawService,
    session: AsyncSession,
    player,
) -> None:
    # The copy is what the player owns, so it is never buffered.
    await service.draw(player.id)

    assert await CopyRepository(session).count_by_player(player.id) == 1


async def test_the_entry_carries_everything_the_row_needs(
    service: DrawService,
    buffer:  DrawBuffer,
    player,
) -> None:
    result = await service.draw(player.id)
    entry  = buffer.entries()[0]

    assert entry.player_id == player.id
    assert entry.print_id  == result.print.id
    assert entry.card_id   == result.card.id
    assert entry.pool_id   == result.pool_id
    assert entry.odds      == pytest.approx(result.odds)
    assert entry.was_pity  is False


# ── Flushing ──────────────────────────────────────────────────────────────────

async def test_several_buffered_draws_are_written_together(
    make_pools,
    make_service,
    flush_draws: Callable,
    session:     AsyncSession,
    player,
) -> None:
    service = make_service(
        pools = make_pools({"core-1": 1.0}),
        pity  = {"enabled": False},
    )
    for _ in range(3):
        await service.draw(player.id)

    assert await flush_draws() == 3
    assert await DrawHistoryRepository(session).count_by_player(player.id) == 3


async def test_a_flush_with_nothing_buffered_writes_nothing(
    flush_draws: Callable,
) -> None:
    assert await flush_draws() == 0


async def test_a_flush_removes_what_it_wrote(
    service:     DrawService,
    buffer:      DrawBuffer,
    flush_draws: Callable,
    player,
) -> None:
    await service.draw(player.id)

    await flush_draws()

    assert buffer.is_empty


async def test_a_flushed_entry_keeps_the_time_of_its_own_draw(
    service:     DrawService,
    flush_draws: Callable,
    session:     AsyncSession,
    player,
) -> None:
    """
    `drawn_at` has a server default, which would date a whole batch to
    whenever the flush ran. Recency and a player's history both read
    this figure.
    """
    before = datetime.now(UTC) - timedelta(seconds=1)
    await service.draw(player.id)
    after = datetime.now(UTC) + timedelta(seconds=1)

    await flush_draws()

    entry = (await DrawHistoryRepository(session).get_history())[0]
    assert before.replace(tzinfo=None) <= entry.drawn_at.replace(tzinfo=None)
    assert entry.drawn_at.replace(tzinfo=None) <= after.replace(tzinfo=None)


class _FailingHistory:
    """
    A draw log whose batch write raises, standing in for the database
    being unreachable at flush time.
    """

    async def record_many(self, entries: Sequence[Mapping[str, object]]) -> int:
        raise RuntimeError("database is on fire")


async def test_a_failed_flush_hands_its_entries_back(
    service: DrawService,
    buffer:  DrawBuffer,
    player,
) -> None:
    await service.draw(player.id)
    service._history = _FailingHistory()

    with pytest.raises(RuntimeError):
        await service.flush()

    assert buffer.pending == 1


# ── Reads That Span The Buffer ────────────────────────────────────────────────
#
# Everything a draw reads off the log has to read the buffer as well, or
# the buffer changes what a draw pays rather than only where its row
# waits. These are the three that do.

async def test_the_daily_bonus_does_not_fire_twice_before_a_flush(
    make_pools,
    make_service,
    player,
) -> None:
    """
    The exploit the buffer would open if the first-of-day check read
    `draw_history` alone: every draw in a flush interval would be the
    player's first of the day.
    """
    daily = {"daily_draw": {"xp": 50, "currencies": {}}}

    service = make_service(
        pools   = make_pools({"core-1": 1.0}),
        pity    = {"enabled": False},
        rewards = {"bonus_rewards": daily},
    )

    first  = await service.draw(player.id)
    second = await service.draw(player.id)

    assert "daily_draw" in first.bonuses
    assert "daily_draw" not in second.bonuses


async def test_the_lifetime_draw_count_includes_buffered_draws(
    make_pools,
    make_service,
    player,
) -> None:
    # `draw_count` fires on every second draw, so the second one only
    # pays if the first is counted while it is still in the buffer.
    every_second = {"draw_count": {"every": 2, "xp": 5, "currencies": {}}}

    service = make_service(
        pools   = make_pools({"core-1": 1.0}),
        pity    = {"enabled": False},
        rewards = {"bonus_rewards": every_second},
    )

    first  = await service.draw(player.id)
    second = await service.draw(player.id)

    assert "draw_count" not in first.bonuses
    assert "draw_count" in second.bonuses


async def test_a_recency_window_sees_a_buffered_draw(
    make_pools,
    make_service,
    player,
) -> None:
    """
    A one-print pool with a one-draw window: the second draw has
    nothing left to offer, so it exhausts its attempts and accepts the
    repeat. Against an unseen buffer it would clear the window on its
    first roll instead.
    """
    recency = {
        "player":       {"enabled": True, "window": 1, "scope": "print"},
        "global":       {"enabled": False, "window": 1, "scope": "print"},
        "max_attempts": 3,
    }

    service = make_service(
        pools   = make_pools({"core-1": 1.0}),
        pity    = {"enabled": False},
        recency = recency,
    )

    first  = await service.draw(player.id)
    second = await service.draw(player.id)

    assert first.roll.exhausted is False
    assert second.roll.exhausted is True


async def test_the_per_card_count_includes_buffered_draws(
    make_pools,
    make_service,
    player,
) -> None:
    service = make_service(
        pools = make_pools({"core-1": 1.0}),
        pity  = {"enabled": False},
    )

    first  = await service.draw(player.id)
    second = await service.draw(player.id)

    assert (first.total_drawn, second.total_drawn) == (1, 2)


async def test_one_players_buffered_draws_do_not_count_for_another(
    make_pools,
    make_service,
    make_player,
    player,
) -> None:
    service = make_service(
        pools = make_pools({"core-1": 1.0}),
        pity  = {"enabled": False},
    )
    other = await make_player()

    await service.draw(player.id)
    theirs = await service.draw(other.id)

    assert theirs.total_drawn == 1


# ── Rollback ──────────────────────────────────────────────────────────────────

async def test_a_rolled_back_draw_leaves_nothing_buffered(
    service: DrawService,
    buffer:  DrawBuffer,
    session: AsyncSession,
    player,
) -> None:
    """
    The copy went back with the transaction, so the entry describing
    the draw is about a draw that did not happen.
    """
    await service.draw(player.id)

    await session.rollback()

    assert buffer.is_empty


async def test_a_committed_draw_survives_a_later_rollback(
    service: DrawService,
    buffer:  DrawBuffer,
    session: AsyncSession,
    player,
) -> None:
    await service.draw(player.id)
    await session.commit()

    await session.rollback()

    assert buffer.pending == 1
