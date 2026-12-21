"""
The content panel: the size of the catalog, and how much of it is owned.

Two sources in one figure. The catalog halves are read off the
in-memory catalog, the ownership halves out of the database, and the
panel exists so the two can be compared: a catalog that shrank while
copies kept their count is a stale catalog rather than a content
change.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

import pytest

from lib.enums import CopyGrade

from tests.database.helpers import persist
from tests.database.factories import (
    build_player,
    build_copy,
)

if TYPE_CHECKING:
    from api.analytics import GameAnalyticsService
    from database.types import AsyncSession


# ── The Panel ─────────────────────────────────────────────────────────────────

@pytest.mark.xfail(
    strict = True,
    raises = AttributeError,
    reason = (
        "content_stats calls self._catalog_counts(), which is defined on "
        "bot.admin.ProcessStats and not on GameAnalyticsService"
    ),
)
async def test_the_content_panel_reports_the_catalog_and_what_is_owned(
    service: GameAnalyticsService,
    session: AsyncSession,
    catalog: dict,
) -> None:
    """
    What the admin panel's content tab asks for, and currently cannot get.

    `content_stats` reaches for `self._catalog_counts()`, a helper that
    exists only on `bot/admin/process_stats.py`, so every call raises
    `AttributeError` before any of the four figures is read. The
    assertions below are the intended result rather than a guess: the
    counts come off the five flat maps of the catalog this fixture built,
    and the two ownership figures off `CopyRepository`.
    """
    player = build_player()
    await persist(session, player)
    await persist(
        session,
        build_copy(
            catalog["pikachu_print"].id, catalog["pikachu"].id, player.id,
        ),
        build_copy(
            catalog["charizard_print"].id, catalog["charizard"].id,
            player.id, grade=CopyGrade.MINT,
        ),
    )

    stats = await service.content_stats()

    assert stats.catalog_counts == {
        "Series":     3,
        "Expansions": 2,
        "Sets":       2,
        "Cards":      3,
        "Prints":     4,
    }
    assert stats.copies == 2
    assert stats.graded_copies == 1


# ── Prints Per Series ─────────────────────────────────────────────────────────

async def test_a_series_is_credited_with_every_print_beneath_it(
    service: GameAnalyticsService,
    catalog: dict,
) -> None:
    """
    The count is pre-flattened onto the series, three levels above the
    print, so a variant has to be credited to its series without
    anything walking expansions and sets to find it.

    This fold and the three below it are read directly rather than
    through `content_stats`, which cannot be called at all until the
    missing helper above lands.
    """
    tally = service._prints_per_series()

    assert tally["Original"] == 3
    assert tally["Scarlet"] == 1


async def test_a_series_holding_no_prints_is_reported_at_zero(
    service: GameAnalyticsService,
    catalog: dict,
) -> None:
    """
    An announced series with no content yet is a row at zero, not an
    absent row: the panel is how someone notices the sync never ran
    for it.
    """
    tally = service._prints_per_series()

    assert tally["Announced"] == 0


async def test_the_series_come_back_largest_first(
    service: GameAnalyticsService,
    catalog: dict,
) -> None:
    tally = service._prints_per_series()

    assert list(tally) == ["Original", "Scarlet", "Announced"]


async def test_every_series_in_the_catalog_is_listed(
    service: GameAnalyticsService,
    catalog: dict,
) -> None:
    tally = service._prints_per_series()

    assert len(tally) == 3
