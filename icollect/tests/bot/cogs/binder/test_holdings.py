from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import datetime

from api.collection import CollectionHoldings

from tests.database.factories import build_copy

if TYPE_CHECKING:
    from typing import Awaitable, Callable
    from api.content import Catalog
    from database.models import CardCopy, Player


# ── Shape ─────────────────────────────────────────────────────────────────────

async def test_an_empty_collection_builds_empty_holdings(
    store:  Catalog,
) -> None:
    holdings = CollectionHoldings.build((), store)

    assert holdings.is_empty
    assert holdings.series      == ()
    assert holdings.copies      == ()
    assert holdings.copy_total  == 0
    assert holdings.card_total  == 0
    assert holdings.prints_held == frozenset()


async def test_holdings_list_only_series_the_player_holds_a_card_in(
    make_copy,
    load_holdings,
    player:   Player,
    catalog:  dict,
) -> None:
    await make_copy("solo")

    holdings = await load_holdings(player.id)
    names    = [row.series.name for row in holdings.series]

    assert names == ["Vintage"]


async def test_holdings_count_copies_and_distinct_cards_separately(
    make_copy,
    load_holdings,
    player: Player,
) -> None:
    await make_copy("solo")
    await make_copy("solo")
    await make_copy("trio")

    holdings = await load_holdings(player.id)

    assert holdings.copy_total == 3
    assert holdings.card_total == 2


async def test_a_series_tallies_every_expansion_beneath_it(
    make_copy,
    load_holdings,
    player: Player,
) -> None:
    await make_copy("solo")
    await make_copy("solo")
    await make_copy("jungle")

    holdings = await load_holdings(player.id)
    vintage  = holdings.series[0]

    assert vintage.copies == 3
    assert vintage.cards  == 2


# ── Ordering ──────────────────────────────────────────────────────────────────

async def test_series_are_listed_oldest_first(
    make_copy,
    load_holdings,
    player: Player,
) -> None:
    await make_copy("modern")
    await make_copy("solo")

    holdings = await load_holdings(player.id)

    assert [row.series.name for row in holdings.series] == ["Vintage", "Modern"]


async def test_expansions_are_listed_oldest_first(
    make_copy,
    load_holdings,
    player:  Player,
    catalog: dict,
) -> None:
    await make_copy("jungle")
    await make_copy("solo")

    holdings = await load_holdings(player.id)
    vintage  = catalog["series"]["vintage"]
    rows     = holdings.expansions(vintage.id)

    assert [row.expansion.name for row in rows] == ["Base", "Jungle"]


async def test_cards_are_listed_in_collector_order(
    make_copy,
    load_holdings,
    player:  Player,
    catalog: dict,
) -> None:
    """
    Collector order, not the order the database grouped them.

    "Solo" is number 20 and is created first; "Trio" is number 4 and is
    created second. A holdings build that kept insertion order, or the
    order the grouped query happened to return, would put them the wrong
    way round and still pass every other test here.
    """
    await make_copy("solo")
    await make_copy("trio")

    holdings = await load_holdings(player.id)
    base     = catalog["expansions"]["base"]
    rows     = holdings.cards(base.id)

    assert [row.card.name for row in rows] == ["Trio", "Solo"]


# ── Copies ────────────────────────────────────────────────────────────────────

async def test_holdings_carry_one_row_per_copy(
    make_copy,
    load_holdings,
    player: Player,
) -> None:
    await make_copy("solo")
    await make_copy("solo")
    await make_copy("trio")

    holdings = await load_holdings(player.id)

    assert len(holdings.copies) == 3


async def test_a_copy_row_carries_the_tag_and_the_print(
    make_copy,
    load_holdings,
    player:  Player,
    catalog: dict,
) -> None:
    """
    The tag is the whole reason the flat list exists.

    It is unique within the player's collection and claimed on every
    copy issued, and before this it reached no binder surface at all —
    a player holding seven of one card could not address any one of the
    seven.
    """
    issued = await make_copy("trio_a")

    holdings = await load_holdings(player.id)
    row      = holdings.copies[0]

    assert row.copy.tag   == issued.tag
    assert row.print.id   == catalog["prints"]["trio_a"].id
    assert row.print.name == "Trio [Holofoil]"
    assert row.card.name  == "Trio"


async def test_copies_are_listed_newest_first(
    make_copy,
    load_holdings,
    player: Player,
) -> None:
    await make_copy("solo",   obtained_at=datetime(2020, 1, 1))
    await make_copy("trio",   obtained_at=datetime(2024, 6, 1))
    await make_copy("jungle", obtained_at=datetime(2022, 3, 1))

    holdings = await load_holdings(player.id)

    assert [row.card.name for row in holdings.copies] == [
        "Trio", "Jungler", "Solo",
    ]


async def test_the_copy_list_spans_every_series(
    make_copy,
    load_holdings,
    player: Player,
) -> None:
    """
    Flat, not scoped. The table is the first screen a player sees, so a
    copy in a series they have one card in is on it without a click.
    """
    await make_copy("solo",   obtained_at=datetime(2020, 1, 1))
    await make_copy("modern", obtained_at=datetime(2024, 1, 1))

    holdings = await load_holdings(player.id)

    assert {row.card.series_id for row in holdings.copies} == {
        row.series.id for row in holdings.series
    }


async def test_per_print_counts_are_tallied_from_the_copies(
    make_copy,
    load_holdings,
    player:  Player,
    catalog: dict,
) -> None:
    """
    Every tally above a copy is derived here rather than grouped in SQL.

    Two copies of one variant and one of the primary print: a build that
    counted cards instead of copies, or that overwrote a print's tally
    on each copy rather than adding to it, would report three prints
    held once each and still pass the totals above.
    """
    await make_copy("trio")
    await make_copy("trio_a")
    await make_copy("trio_a")

    holdings = await load_holdings(player.id)
    held     = holdings.card(catalog["cards"]["trio"].id)

    assert held is not None
    assert [copies for _, copies in held.prints] == [1, 2, 0]


# ── Cards and prints ──────────────────────────────────────────────────────────

async def test_a_card_total_sums_its_prints(
    make_copy,
    load_holdings,
    player:  Player,
    catalog: dict,
) -> None:
    await make_copy("trio")
    await make_copy("trio_a")
    await make_copy("trio_a")

    holdings = await load_holdings(player.id)
    held     = holdings.card(catalog["cards"]["trio"].id)

    assert held is not None
    assert held.copies == 3


async def test_a_card_lists_every_print_including_unheld_ones(
    make_copy,
    load_holdings,
    player:  Player,
    catalog: dict,
) -> None:
    """
    An unheld print appears at zero rather than being left out.

    The repository's mapping only carries prints a player holds, so the
    zero rows are put back by the build. Without them a card held in one
    of three prints would render identically to a card held in one of
    one, which is the gap the card page exists to show.
    """
    await make_copy("trio")

    holdings = await load_holdings(player.id)
    held     = holdings.card(catalog["cards"]["trio"].id)

    assert held is not None
    assert len(held.prints)  == 3
    assert held.print_count  == 1
    assert [copies for _, copies in held.prints] == [1, 0, 0]


async def test_a_cards_primary_print_is_listed_first(
    make_copy,
    load_holdings,
    player:  Player,
    catalog: dict,
) -> None:
    await make_copy("trio_a")

    holdings = await load_holdings(player.id)
    held     = holdings.card(catalog["cards"]["trio"].id)

    assert held is not None
    assert held.prints[0][0].is_primary


async def test_a_card_is_complete_only_when_every_print_is_held(
    make_copy,
    load_holdings,
    player:  Player,
    catalog: dict,
) -> None:
    await make_copy("trio")
    await make_copy("trio_a")

    holdings = await load_holdings(player.id)
    trio     = holdings.card(catalog["cards"]["trio"].id)
    assert trio is not None and not trio.is_complete

    await make_copy("trio_b")

    holdings = await load_holdings(player.id)
    trio     = holdings.card(catalog["cards"]["trio"].id)
    assert trio is not None and trio.is_complete


async def test_a_card_the_player_does_not_hold_is_absent(
    make_copy,
    load_holdings,
    player:  Player,
    catalog: dict,
) -> None:
    await make_copy("solo")

    holdings = await load_holdings(player.id)

    assert holdings.card(catalog["cards"]["unheld"].id) is None


# ── Lookups ───────────────────────────────────────────────────────────────────

async def test_expansions_is_empty_for_a_series_holding_nothing(
    make_copy,
    load_holdings,
    player:  Player,
    catalog: dict,
) -> None:
    await make_copy("solo")

    holdings = await load_holdings(player.id)

    assert holdings.expansions(catalog["series"]["modern"].id) == ()


async def test_cards_is_empty_for_an_expansion_holding_nothing(
    make_copy,
    load_holdings,
    player:  Player,
    catalog: dict,
) -> None:
    await make_copy("solo")

    holdings = await load_holdings(player.id)

    assert holdings.cards(catalog["expansions"]["jungle"].id) == ()


async def test_series_and_expansion_lookups_agree_with_the_lists(
    make_copy,
    load_holdings,
    player:  Player,
    catalog: dict,
) -> None:
    await make_copy("solo")
    await make_copy("jungle")

    holdings  = await load_holdings(player.id)
    vintage   = catalog["series"]["vintage"].id
    base      = catalog["expansions"]["base"].id

    assert holdings.series_by_id(vintage) is holdings.series[0]
    assert holdings.expansion_by_id(base) is holdings.expansions(vintage)[0]


async def test_lookups_answer_none_for_something_held_nothing_of(
    make_copy,
    load_holdings,
    player:  Player,
    catalog: dict,
) -> None:
    await make_copy("solo")

    holdings = await load_holdings(player.id)

    assert holdings.series_by_id(catalog["series"]["modern"].id) is None
    assert holdings.expansion_by_id(catalog["expansions"]["latest"].id) is None


# ── The catalog boundary ──────────────────────────────────────────────────────

# Built rather than persisted, because the row these need cannot be
# persisted: `copies.print_id` carries a RESTRICT foreign key, so a print
# the catalog has never heard of has no row to point at. `build` queries
# nothing, so an unpersisted copy is enough.

def _orphan(n: int) -> CardCopy:
    """A copy of a print no catalog contains."""
    return build_copy("not_in_the_catalog", "nor_this", 1, print_sequence=n)


async def test_a_copy_whose_print_is_missing_from_the_catalog_is_dropped(
    store: Catalog,
) -> None:
    """
    A copy of a print the catalog cannot resolve leaves the binder
    rather than raising.

    The catalog is built once at startup, so a print synced since then
    is absent from it. Rendering a row with no name is the worse
    answer, and the copy reappears once the catalog is rebuilt.
    """
    holdings = CollectionHoldings.build([_orphan(n) for n in range(3)], store)

    assert holdings.is_empty
    assert holdings.copies     == ()
    assert holdings.copy_total == 0


async def test_a_dropped_copy_does_not_take_its_neighbours_with_it(
    store:   Catalog,
    catalog: dict,
) -> None:
    solo     = catalog["prints"]["solo"]
    at       = datetime(2020, 1, 1)
    holdings = CollectionHoldings.build(
        [
            build_copy(solo.id, solo.card_id, 1, obtained_at=at),
            build_copy(solo.id, solo.card_id, 1, obtained_at=at),
            _orphan(99),
        ],
        store,
    )

    assert len(holdings.copies) == 2
    assert holdings.copy_total  == 2
    assert holdings.card_total  == 1


# ── Collections seam ──────────────────────────────────────────────────────────

async def test_prints_held_is_the_set_a_scope_intersection_needs(
    make_copy,
    load_holdings,
    player:  Player,
    catalog: dict,
) -> None:
    """
    Progress against any group of prints is one set intersection.

    This is the whole seam the collections subsystem sits on, so it is
    pinned here rather than left to the first caller to discover.
    """
    await make_copy("trio")
    await make_copy("trio_a")

    holdings = await load_holdings(player.id)
    scope    = {
        catalog["prints"]["trio"].id,
        catalog["prints"]["trio_a"].id,
        catalog["prints"]["trio_b"].id,
    }

    assert len(scope & holdings.prints_held) == 2
