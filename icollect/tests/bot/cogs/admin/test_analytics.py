"""
The windowed draw aggregates behind the Game Analytics panel.

These run against real repositories on in-memory SQLite, because the whole
point of the new queries is the SQL: the window is a range on the log's
primary key rather than a timestamp cutoff, and getting that boundary
wrong would misreport every figure on the panel without failing anything.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
import uuid

import pytest

from lib.enums import CardRarity
from database.repositories import DrawHistoryRepository

from api.analytics import GameAnalyticsService

if TYPE_CHECKING:
    from database.types import AsyncSession


# ── Helpers ───────────────────────────────────────────────────────────────────

async def log(
    history:   DrawHistoryRepository,
    *,
    player_id: int,
    card_id:   str,
    print_id:  str | None = None,
    was_pity:  bool | None = None,
) -> None:
    """Append one draw to the log."""
    await history.record(
        player_id = player_id,
        print_id  = print_id or card_id,
        card_id   = card_id,
        copy_id   = uuid.uuid4(),
        pool_id   = "drawpool",
        odds      = 1.0,
        was_pity  = was_pity,
    )


@pytest.fixture
def history(session: AsyncSession) -> DrawHistoryRepository:
    return DrawHistoryRepository(session)


# ── Window Boundary ───────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_empty_log_reports_zero_not_an_error(
    history: DrawHistoryRepository,
) -> None:
    assert await history.latest_id() == 0
    assert await history.count_since(0) == 0
    assert await history.count_drawers() == 0
    assert await history.count_pity() == 0
    assert await history.count_by_card_ids() == []


@pytest.mark.asyncio
async def test_count_since_is_exclusive_of_the_boundary(
    history: DrawHistoryRepository,
) -> None:
    """
    `since` is the id the window starts *after*. Off by one here would
    fold one extra draw into every windowed figure.
    """
    for _ in range(5):
        await log(history, player_id=1, card_id="card_a")

    latest = await history.latest_id()

    assert latest == 5
    assert await history.count_since(0) == 5
    assert await history.count_since(2) == 3
    assert await history.count_since(latest) == 0


@pytest.mark.asyncio
async def test_drawers_counts_distinct_players_inside_the_window(
    history: DrawHistoryRepository,
) -> None:
    await log(history, player_id=1, card_id="card_a")
    await log(history, player_id=1, card_id="card_a")
    await log(history, player_id=2, card_id="card_a")
    boundary = await history.latest_id()
    await log(history, player_id=3, card_id="card_a")

    assert await history.count_drawers() == 3
    assert await history.count_drawers(since=boundary) == 1


# ── Pity ──────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_pity_counts_only_true_never_null(
    history: DrawHistoryRepository,
) -> None:
    """
    Rows written before `was_pity` existed hold NULL. Counting those as
    non-pity is right; counting them as pity, or letting `is not True`
    sweep them in, would inflate the rate on any historic log.
    """
    await log(history, player_id=1, card_id="card_a", was_pity=True)
    await log(history, player_id=1, card_id="card_a", was_pity=False)
    await log(history, player_id=1, card_id="card_a", was_pity=None)

    assert await history.count_pity() == 1


@pytest.mark.asyncio
async def test_pity_respects_the_window(
    history: DrawHistoryRepository,
) -> None:
    await log(history, player_id=1, card_id="card_a", was_pity=True)
    boundary = await history.latest_id()
    await log(history, player_id=1, card_id="card_a", was_pity=True)

    assert await history.count_pity() == 2
    assert await history.count_pity(since=boundary) == 1


# ── Per-card Grouping ─────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_card_counts_come_back_descending(
    history: DrawHistoryRepository,
) -> None:
    for _ in range(3):
        await log(history, player_id=1, card_id="card_common")
    await log(history, player_id=1, card_id="card_rare")
    for _ in range(2):
        await log(history, player_id=1, card_id="card_mid")

    assert await history.count_by_card_ids() == [
        ("card_common", 3),
        ("card_mid", 2),
        ("card_rare", 1),
    ]


@pytest.mark.asyncio
async def test_card_counts_honour_limit_and_window(
    history: DrawHistoryRepository,
) -> None:
    await log(history, player_id=1, card_id="card_old")
    boundary = await history.latest_id()
    for _ in range(2):
        await log(history, player_id=1, card_id="card_new")

    assert await history.count_by_card_ids(limit=1) == [("card_new", 2)]
    assert await history.count_by_card_ids(since=boundary) == [("card_new", 2)]


# ── Per-print Grouping ────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_print_counts_group_separately_from_cards(
    history: DrawHistoryRepository,
) -> None:
    """
    One card's variants are separate prints. Folding them into the card
    count would hide which variant players actually pull, which is the
    figure a rarity table is tuned against.
    """
    for _ in range(3):
        await log(history, player_id=1, card_id="card_a", print_id="print_holo")
    await log(history, player_id=1, card_id="card_a", print_id="print_plain")

    assert await history.count_by_card_ids() == [("card_a", 4)]
    assert await history.count_by_print_ids() == [
        ("print_holo", 3),
        ("print_plain", 1),
    ]


@pytest.mark.asyncio
async def test_print_counts_honour_limit_and_window(
    history: DrawHistoryRepository,
) -> None:
    await log(history, player_id=1, card_id="card_a", print_id="print_old")
    boundary = await history.latest_id()
    for _ in range(2):
        await log(history, player_id=1, card_id="card_a", print_id="print_new")

    assert await history.count_by_print_ids(limit=1) == [("print_new", 2)]
    assert await history.count_by_print_ids(since=boundary) == [
        ("print_new", 2)
    ]


# ── Catalog Resolution ────────────────────────────────────────────────────────

class FakeCard:
    def __init__(self, rarity: CardRarity, name: str) -> None:
        self.rarity = rarity
        self.name   = name


class Named:
    """Stands in for a catalog expansion or series, which only lend a name."""

    def __init__(self, name: str) -> None:
        self.name = name


class FakePrint:
    def __init__(
        self,
        name:      str,
        expansion: str,
        series:    str,
    ) -> None:
        self.name      = name
        self.expansion = Named(expansion)
        self.series    = Named(series)


class FakeCatalog:
    """A catalog holding two of the three cards and prints the log names."""

    def __init__(self) -> None:
        self._cards = {
            "card_a": FakeCard(CardRarity.TCG_COMMON, "Alpha"),
            "card_b": FakeCard(CardRarity.TCG_COMMON, "Beta"),
        }
        self._prints = {
            "print_a": FakePrint("Alpha", "Base Set", "Original"),
            "print_b": FakePrint("Beta [Holofoil]", "Base Set", "Original"),
            "print_c": FakePrint("Gamma", "Jungle", "Original"),
        }

    def card(self, card_id: str):
        return self._cards.get(card_id)

    def print(self, print_id: str):
        return self._prints.get(print_id)


# `pool_ids` is the only member the service reads off the manager, and
# none of the fold helpers below reach it. A real `PoolManager` needs a
# real catalog behind it, which is the suite these tests are not.
class FakePools:
    pool_ids: tuple[str, ...] = ()


def build_service(session: AsyncSession) -> GameAnalyticsService:
    # No bot stand-in: the service takes the two projections directly
    # now, which is what the phase 7 split bought. It used to need a
    # `BotClient` double to report a card name.
    return GameAnalyticsService(
        session,
        catalog = FakeCatalog(),
        pools   = FakePools(),
        window  = 100,
    )


@pytest.mark.asyncio
async def test_rarity_tally_folds_cards_of_the_same_rarity(
    session: AsyncSession,
) -> None:
    service = build_service(session)

    tally = service._rarity_tally([("card_a", 3), ("card_b", 2)])

    assert tally == {CardRarity.TCG_COMMON: 5}


@pytest.mark.asyncio
async def test_rarity_tally_skips_cards_the_catalog_lost(
    session: AsyncSession,
) -> None:
    """
    A card id the catalog no longer holds means the catalog was rebuilt
    since that draw. Guessing a rarity for it would misreport the split;
    dropping it under-reports the total, which is the honest failure.
    """
    service = build_service(session)

    tally = service._rarity_tally([("card_a", 3), ("card_gone", 99)])

    assert tally == {CardRarity.TCG_COMMON: 3}


@pytest.mark.asyncio
async def test_named_prints_falls_back_to_the_id(
    session: AsyncSession,
) -> None:
    """
    The count survives the name. Dropping a print the catalog lost would
    under-report a total nobody could reconcile against the log.
    """
    service = build_service(session)

    named = service._named_prints(
        [("print_a", 3), ("print_gone", 2), ("print_b", 1)], limit=3
    )

    assert named == [("Alpha", 3), ("print_gone", 2), ("Beta [Holofoil]", 1)]


@pytest.mark.asyncio
async def test_named_prints_respects_its_limit(
    session: AsyncSession,
) -> None:
    service = build_service(session)

    named = service._named_prints([("print_a", 3), ("print_b", 1)], limit=1)

    assert named == [("Alpha", 3)]


@pytest.mark.asyncio
async def test_fold_prints_sums_siblings_under_one_parent(
    session: AsyncSession,
) -> None:
    """
    Two prints of the same expansion are one row on the panel. Folding on
    the print instead would report the expansion twice at half its weight.
    """
    service = build_service(session)
    counts  = [("print_a", 3), ("print_b", 2), ("print_c", 4)]

    folded = service._fold_prints(
        counts, lambda entry: entry.expansion.name, limit=10
    )

    assert folded == [("Base Set", 5), ("Jungle", 4)]


@pytest.mark.asyncio
async def test_fold_prints_drops_prints_the_catalog_lost(
    session: AsyncSession,
) -> None:
    """
    A lost print has no parentage to fold onto, so it contributes to
    nothing rather than to an invented parent.
    """
    service = build_service(session)

    folded = service._fold_prints(
        [("print_a", 3), ("print_gone", 99)],
        lambda entry: entry.series.name,
        limit = 10,
    )

    assert folded == [("Original", 3)]


@pytest.mark.asyncio
async def test_fold_prints_respects_its_limit(
    session: AsyncSession,
) -> None:
    service = build_service(session)
    counts  = [("print_a", 3), ("print_c", 4)]

    folded = service._fold_prints(
        counts, lambda entry: entry.expansion.name, limit=1
    )

    assert folded == [("Jungle", 4)]
