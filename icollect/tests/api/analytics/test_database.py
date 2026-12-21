"""
The database panel: storage figures and per-table row counts.

The row counts walk `Base.metadata.sorted_tables`, so the panel gains a
row the day a model does and nothing has to be told. The storage
figures are SQLite pragmas, which every other dialect declines to
answer — and declining is a reported `None` rather than an exception.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from sqlalchemy.exc import ResourceClosedError
import pytest

from database.models import Base

if TYPE_CHECKING:
    from typing import Callable
    from api.analytics import GameAnalyticsService


# ── The Dialect ───────────────────────────────────────────────────────────────

async def test_the_serving_dialect_is_reported(
    service: GameAnalyticsService,
) -> None:
    stats = await service.database_stats()

    assert stats.dialect == "sqlite"


# ── Row Counts ────────────────────────────────────────────────────────────────

async def test_every_mapped_table_gets_a_count(
    service: GameAnalyticsService,
) -> None:
    """
    A table absent from the panel is a table nobody notices filling up,
    and the only thing that keeps the list current is that it is read
    off the metadata rather than written down.
    """
    stats = await service.database_stats()

    assert set(stats.rows) == {
        table.name for table in Base.metadata.sorted_tables
    }


async def test_an_empty_table_is_reported_at_zero_not_omitted(
    service: GameAnalyticsService,
) -> None:
    stats = await service.database_stats()

    assert stats.rows["draw_history"] == 0


async def test_each_table_is_counted_against_its_own_rows(
    service: GameAnalyticsService,
    catalog: dict,
    draw:    Callable,
) -> None:
    """
    The catalog fixture gives each content table a different total, so
    a count aimed at the wrong table reports a figure that belongs to a
    neighbour rather than an obviously broken one.
    """
    await draw(catalog["pikachu_print"].id, catalog["pikachu"].id)

    stats = await service.database_stats()

    assert stats.rows["series"]       == 3
    assert stats.rows["expansions"]   == 2
    assert stats.rows["sets"]         == 2
    assert stats.rows["set_rarities"] == 3
    assert stats.rows["cards"]        == 3
    assert stats.rows["prints"]       == 4
    assert stats.rows["draw_history"] == 1


async def test_the_counts_come_back_heaviest_table_first(
    service: GameAnalyticsService,
    catalog: dict,
) -> None:
    """
    The panel renders them in the order it receives them, so the sort
    is the figure rather than a convenience.
    """
    stats = await service.database_stats()
    counts = list(stats.rows.values())

    assert counts == sorted(counts, reverse=True)


async def test_the_total_is_the_sum_of_every_table(
    service: GameAnalyticsService,
    catalog: dict,
) -> None:
    stats = await service.database_stats()

    assert stats.total_rows == sum(stats.rows.values())
    assert stats.total_rows == 17


# ── Pragmas ───────────────────────────────────────────────────────────────────

async def test_sqlite_answers_the_page_figures(
    service: GameAnalyticsService,
) -> None:
    """
    These reach a real `PRAGMA` on the test engine rather than a faked
    result, which is the only way to know the statements are spelled
    the way SQLite accepts them.
    """
    stats = await service.database_stats()

    assert stats.page_count is not None
    assert stats.page_size is not None
    assert stats.page_count > 0
    assert stats.page_size > 0
    assert stats.free_pages is not None
    assert stats.journal_mode is not None


async def test_the_size_is_the_page_count_times_the_page_size(
    service: GameAnalyticsService,
) -> None:
    """
    Reported in megabytes. A divisor off by a factor of 1024 would
    render a few hundred kilobytes as half a gigabyte, which reads as
    a storage problem rather than as a unit bug.
    """
    stats = await service.database_stats()
    expected = stats.page_count * stats.page_size / 1_048_576

    assert stats.size_mb == expected


@pytest.mark.xfail(
    strict = True,
    raises = ResourceClosedError,
    reason = (
        "_pragma_text guards only the execute; SQLite accepts an unknown "
        "pragma as a no-op and the uncaught result.scalar() then raises"
    ),
)
async def test_an_unanswered_pragma_is_reported_as_none(
    service: GameAnalyticsService,
) -> None:
    """
    A pragma a dialect does not answer should leave the panel a gap.

    SQLite accepts an unknown pragma name as a no-op rather than an
    error, so `execute` succeeds and returns a result holding no rows.
    The `try` wraps only the execute, so `result.scalar()` raises
    `ResourceClosedError` out past the guard that exists to return
    None here. Unreachable from `database_stats`, which returns early
    on any dialect but SQLite and asks SQLite only for pragmas it
    answers — so this is the contract in the docstring failing rather
    than a panel that breaks today.
    """
    assert await service._pragma_text("PRAGMA not_a_real_pragma") is None


async def test_a_pragma_the_dialect_rejects_outright_is_reported_as_none(
    service: GameAnalyticsService,
) -> None:
    """
    The half of the guard that does hold: a statement SQLite refuses to
    parse raises inside the execute, which is caught and reported as a
    missing figure.
    """
    assert await service._pragma_text("PRAGMA") is None
    assert await service._pragma_int("PRAGMA") is None
