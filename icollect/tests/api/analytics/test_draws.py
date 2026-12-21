"""
The draw panel: the log aggregated whole, and inside its window.

The window is a range on the log's primary key rather than a timestamp
cutoff, so "recent" means the last `window` entries. `draw_stats` is
the one method that reads both halves and the catalog in a single
pass, and the figure that gives it away is `window` itself: it reports
the entries actually sampled, which is smaller than the configured
window on a log shorter than one.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from lib.enums import CardRarity

if TYPE_CHECKING:
    from typing import Awaitable, Callable
    from api.analytics import GameAnalyticsService


# ── An Empty Log ──────────────────────────────────────────────────────────────

async def test_an_empty_log_reports_zero_rather_than_failing(
    service: GameAnalyticsService,
    catalog: dict,
) -> None:
    """
    The panel opens on a fresh database during setup, so every figure
    has to have an empty form. `window` at zero is the one that matters:
    `max(latest - window, 0)` against a `latest` of zero is where an
    unguarded subtraction would produce a negative boundary.
    """
    stats = await service.draw_stats()

    assert stats.total == 0
    assert stats.recent == 0
    assert stats.window == 0
    assert stats.drawers == 0
    assert stats.recent_drawers == 0
    assert stats.pity_draws == 0
    assert stats.top_rarities == {}
    assert stats.top_prints == []
    assert stats.pity_rate == 0.0


# ── Totals ────────────────────────────────────────────────────────────────────

async def test_every_logged_draw_counts_towards_the_total(
    service: GameAnalyticsService,
    catalog: dict,
    draw:    Callable[..., Awaitable[None]],
) -> None:
    for _ in range(3):
        await draw(catalog["pikachu_print"].id, catalog["pikachu"].id)

    stats = await service.draw_stats()

    assert stats.total == 3
    assert stats.recent == 3


async def test_distinct_drawers_are_counted_once_each(
    service: GameAnalyticsService,
    catalog: dict,
    draw:    Callable[..., Awaitable[None]],
) -> None:
    print_id, card_id = catalog["pikachu_print"].id, catalog["pikachu"].id
    await draw(print_id, card_id, player_id=700_001)
    await draw(print_id, card_id, player_id=700_001)
    await draw(print_id, card_id, player_id=700_002)

    stats = await service.draw_stats()

    assert stats.total == 3
    assert stats.drawers == 2
    assert stats.recent_drawers == 2


# ── The Window ────────────────────────────────────────────────────────────────

async def test_the_window_reports_what_was_sampled_not_what_was_asked(
    service: GameAnalyticsService,
    catalog: dict,
    draw:    Callable[..., Awaitable[None]],
) -> None:
    """
    A log of two entries under a window of five samples two. Reporting
    five would put every windowed figure over a denominator that never
    existed, and the pity rate is computed against it.
    """
    for _ in range(2):
        await draw(catalog["pikachu_print"].id, catalog["pikachu"].id)

    stats = await service.draw_stats()

    assert stats.window == 2
    assert stats.recent == 2


async def test_draws_older_than_the_window_leave_the_recent_figures(
    make_service: Callable[..., GameAnalyticsService],
    catalog:      dict,
    draw:         Callable[..., Awaitable[None]],
) -> None:
    """
    Six entries under a window of two: the total keeps all six and the
    recent figures keep the last two. A window applied to the total, or
    not applied to the window figures, collapses the two columns the
    panel exists to compare.
    """
    print_id, card_id = catalog["pikachu_print"].id, catalog["pikachu"].id
    for _ in range(4):
        await draw(print_id, card_id, player_id=700_001)
    for _ in range(2):
        await draw(print_id, card_id, player_id=700_002)

    stats = await make_service(window=2).draw_stats()

    assert stats.total == 6
    assert stats.recent == 2
    assert stats.window == 2
    assert stats.drawers == 2
    assert stats.recent_drawers == 1


# ── Pity ──────────────────────────────────────────────────────────────────────

async def test_pity_draws_are_counted_inside_the_window_only(
    make_service: Callable[..., GameAnalyticsService],
    catalog:      dict,
    draw:         Callable[..., Awaitable[None]],
) -> None:
    print_id, card_id = catalog["pikachu_print"].id, catalog["pikachu"].id
    await draw(print_id, card_id, was_pity=True)
    await draw(print_id, card_id, was_pity=True)
    await draw(print_id, card_id, was_pity=False)
    await draw(print_id, card_id, was_pity=True)

    stats = await make_service(window=2).draw_stats()

    assert stats.pity_draws == 1
    assert stats.recent == 2
    assert stats.pity_rate == 50.0


# ── Pools ─────────────────────────────────────────────────────────────────────

async def test_each_configured_pool_gets_its_all_time_tally(
    service: GameAnalyticsService,
    catalog: dict,
    draw:    Callable[..., Awaitable[None]],
) -> None:
    print_id, card_id = catalog["pikachu_print"].id, catalog["pikachu"].id
    await draw(print_id, card_id, pool_id="standard")
    await draw(print_id, card_id, pool_id="standard")
    await draw(print_id, card_id, pool_id="premium")

    stats = await service.draw_stats()

    assert stats.draws_per_pool == {"standard": 2, "premium": 1}


async def test_a_configured_pool_nobody_drew_appears_at_zero(
    service: GameAnalyticsService,
    catalog: dict,
    draw:    Callable[..., Awaitable[None]],
) -> None:
    """
    The pool list comes off the pool manager rather than off the log,
    so a pool that has never paid out is how someone notices it is
    unreachable.
    """
    await draw(
        catalog["pikachu_print"].id, catalog["pikachu"].id,
        pool_id = "standard",
    )

    stats = await service.draw_stats()

    assert stats.draws_per_pool == {"standard": 1, "premium": 0}


async def test_a_pool_the_log_names_but_the_config_does_not_is_left_out(
    make_service: Callable[..., GameAnalyticsService],
    catalog:      dict,
    draw:         Callable[..., Awaitable[None]],
) -> None:
    """
    A pool removed from the config keeps its historic draws in the log.
    They stay in the total and leave the per-pool table, because the
    table is a list of pools that exist rather than of ids ever seen.
    """
    print_id, card_id = catalog["pikachu_print"].id, catalog["pikachu"].id
    await draw(print_id, card_id, pool_id="standard")
    await draw(print_id, card_id, pool_id="retired_event")

    stats = await make_service(pool_ids=("standard",)).draw_stats()

    assert stats.draws_per_pool == {"standard": 1}
    assert stats.total == 2


# ── Catalog Resolution ────────────────────────────────────────────────────────

async def test_rarities_are_resolved_off_the_catalog(
    service: GameAnalyticsService,
    catalog: dict,
    draw:    Callable[..., Awaitable[None]],
) -> None:
    """
    The log stores a card id and no rarity, so the split is only as
    right as the catalog lookup behind it.
    """
    await draw(catalog["pikachu_print"].id, catalog["pikachu"].id)
    await draw(catalog["potion_print"].id, catalog["potion"].id)
    await draw(catalog["charizard_print"].id, catalog["charizard"].id)

    stats = await service.draw_stats()

    assert stats.top_rarities == {
        CardRarity.TCG_COMMON:    2,
        CardRarity.TCG_RARE_HOLO: 1,
    }


async def test_the_most_drawn_prints_come_back_named_and_in_order(
    service: GameAnalyticsService,
    catalog: dict,
    draw:    Callable[..., Awaitable[None]],
) -> None:
    for _ in range(2):
        await draw(catalog["charizard_holo"].id, catalog["charizard"].id)
    await draw(catalog["pikachu_print"].id, catalog["pikachu"].id)

    stats = await service.draw_stats()

    assert stats.top_prints == [
        ("Charizard [Reverse Holo]", 2),
        ("Pikachu", 1),
    ]


async def test_a_card_s_variants_fold_up_to_one_expansion_and_series(
    service: GameAnalyticsService,
    catalog: dict,
    draw:    Callable[..., Awaitable[None]],
) -> None:
    """
    Two prints of one card are two rows in `top_prints` and one row in
    each table above it, which is the whole reason the folds take the
    print counts rather than the card ones.
    """
    await draw(catalog["charizard_print"].id, catalog["charizard"].id)
    await draw(catalog["charizard_holo"].id, catalog["charizard"].id)
    await draw(catalog["potion_print"].id, catalog["potion"].id)

    stats = await service.draw_stats()

    assert stats.top_expansions == [("Base", 2), ("Paldea", 1)]
    assert stats.top_series == [("Original", 2), ("Scarlet", 1)]


async def test_the_catalog_tables_cover_the_window_not_the_whole_log(
    make_service: Callable[..., GameAnalyticsService],
    catalog:      dict,
    draw:         Callable[..., Awaitable[None]],
) -> None:
    """
    The rarity split and the three top tables are windowed figures, so
    a rarity nobody has drawn lately leaves them while the total keeps
    the draw.
    """
    await draw(catalog["charizard_print"].id, catalog["charizard"].id)
    await draw(catalog["pikachu_print"].id, catalog["pikachu"].id)
    await draw(catalog["pikachu_print"].id, catalog["pikachu"].id)

    stats = await make_service(window=2).draw_stats()

    assert stats.total == 3
    assert stats.top_rarities == {CardRarity.TCG_COMMON: 2}
    assert stats.top_prints == [("Pikachu", 2)]
    assert stats.top_series == [("Original", 2)]
