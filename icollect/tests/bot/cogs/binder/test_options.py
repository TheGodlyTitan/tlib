"""
The binder's filters and sort orders: `BinderFilter` and `BinderOrder`.

Both run in memory over the copies the holdings already carry, so every
case here is a list in and a list out, with no view and no interaction.
What they replace is a page turn: an unfiltered collection of three
thousand copies is two hundred pages, which the page-jump modal is the
only way through.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from pathlib import Path
import yaml

import pytest

from lib.enums import (
    CardRarity,
    CopyGrade,
)
from bot.ui import (
    BinderOptions,
    BinderPrints,
    BinderFilter,
    BinderOrder,
)

if TYPE_CHECKING:
    from database.models import Player


UI_YML   = Path(__file__).parents[4] / "config" / "icons" / "ui.yml"
UI_ICONS = yaml.safe_load(UI_YML.read_text(encoding="utf-8"))


def names(rows) -> list[str]:
    """The card name of each row, for an order assertion."""
    return [row.card.name for row in rows]


def tags(rows) -> list[str]:
    """The tag of each row, for a filter assertion."""
    return [row.copy.tag for row in rows]


# ── Icons ─────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize(
    "order",
    list(BinderOrder),
    ids = lambda order: order.name,
)
def test_every_order_has_an_icon_defined_in_ui_yml(order) -> None:
    """
    Two gaps this closes, the same two the catalog's own version
    closes: an order member added without an entry in `_ORDER_ICONS`,
    which raises mid-embed, and an entry pointing at a key `ui.yml` does
    not define, which silently renders the fallback emoji.
    """
    assert order.icon in UI_ICONS


# ── Order ─────────────────────────────────────────────────────────────────────

async def test_newest_first_is_the_default_and_the_build_order(
    make_copy,
    load_holdings,
    player: Player,
) -> None:
    """
    The holdings sort the flat list newest first at build time, so the
    default order costs no sort and cannot disagree with it.
    """
    first  = await make_copy("solo")
    second = await make_copy("trio")

    holdings = await load_holdings(player.id)
    rows     = BinderOptions.default().apply(holdings.copies)

    assert BinderOptions.default().order is BinderOrder.OBTAINED_DESC
    assert tags(rows) == [second.tag, first.tag]


async def test_oldest_first_reverses_it(
    make_copy,
    load_holdings,
    player: Player,
) -> None:
    first  = await make_copy("solo")
    second = await make_copy("trio")

    holdings = await load_holdings(player.id)
    rows     = BinderOrder.OBTAINED_ASC.apply(holdings.copies)

    assert tags(rows) == [first.tag, second.tag]


async def test_collector_order_runs_series_then_expansion_then_number(
    make_copy,
    load_holdings,
    player: Player,
) -> None:
    """
    The order the cards were printed in, which is not the order the
    copies were obtained in and not alphabetical either.

    Trio is #4 and Solo is #20, both in Base; Jungle follows Base
    within the same series, and the Modern series follows both. The
    position comes from the expansion's own `cards` tuple rather than
    from parsing the number here, because "SWSH284" and "TG12" are both
    real collector numbers.
    """
    await make_copy("modern")
    await make_copy("solo")
    await make_copy("jungle")
    await make_copy("trio")

    holdings = await load_holdings(player.id)
    rows     = BinderOrder.NUMBER_ASC.apply(holdings.copies)

    assert names(rows) == ["Trio", "Solo", "Jungler", "Moderner"]


async def test_grade_highest_first_puts_ungraded_copies_last(
    make_copy,
    load_holdings,
    player: Player,
) -> None:
    """
    An ungraded copy reads as `CopyGrade.UNGRADED`, which is 0.0, so it
    sorts below every graded copy rather than being dropped or treated
    as perfect.
    """
    ungraded = await make_copy("solo")
    mint     = await make_copy("trio", grade=CopyGrade.MINT)
    poor     = await make_copy("jungle", grade=CopyGrade.POOR)

    holdings = await load_holdings(player.id)
    rows     = BinderOrder.GRADE_DESC.apply(holdings.copies)

    assert tags(rows) == [mint.tag, poor.tag, ungraded.tag]


async def test_rarity_highest_first_means_scarcest_first(
    make_copy,
    load_holdings,
    player: Player,
) -> None:
    """
    A *higher* rarity is a *lower* pull chance, which is the easy thing
    to get backwards. The suite's catalog configures one rarity, so
    what is asserted is that the order is total and keeps every row;
    the direction is stated by `_scarcity` and shared with
    `CardCatalogOrder`.
    """
    await make_copy("solo")
    await make_copy("trio")

    holdings = await load_holdings(player.id)
    rows     = BinderOrder.RARITY_DESC.apply(holdings.copies)

    assert len(rows) == 2
    assert set(tags(rows)) == set(tags(holdings.copies))


# ── Search ────────────────────────────────────────────────────────────────────

async def test_search_matches_part_of_a_card_name(
    make_copy,
    load_holdings,
    player: Player,
) -> None:
    await make_copy("solo")
    await make_copy("jungle")

    holdings = await load_holdings(player.id)
    rows     = BinderFilter(search="jung").apply(holdings.copies)

    assert names(rows) == ["Jungler"]


async def test_search_ignores_case(
    make_copy,
    load_holdings,
    player: Player,
) -> None:
    await make_copy("solo")

    holdings = await load_holdings(player.id)

    assert names(BinderFilter(search="SOLO").apply(holdings.copies)) == [
        "Solo",
    ]


async def test_search_falls_back_to_an_exact_tag(
    make_copy,
    load_holdings,
    player: Player,
) -> None:
    """
    One field for two things, which is what keeps the modal inside
    Discord's five components. A tag is what a player reads off the
    screen in front of them; a name is what they type from memory, so
    the name is tried first.
    """
    await make_copy("solo")
    wanted = await make_copy("trio")

    holdings = await load_holdings(player.id)
    rows     = BinderFilter(search=wanted.tag.lower()).apply(holdings.copies)

    assert tags(rows) == [wanted.tag]


async def test_a_search_matching_nothing_returns_nothing(
    make_copy,
    load_holdings,
    player: Player,
) -> None:
    await make_copy("solo")

    holdings = await load_holdings(player.id)

    assert BinderFilter(search="charizard").apply(holdings.copies) == []


# ── Filters ───────────────────────────────────────────────────────────────────

async def test_a_rarity_filter_admits_only_the_rarities_asked_for(
    make_copy,
    load_holdings,
    player: Player,
) -> None:
    await make_copy("solo")

    holdings = await load_holdings(player.id)
    held     = frozenset({CardRarity.TCG_COMMON})
    other    = frozenset({CardRarity.TCG_RARE_HOLO})

    assert len(BinderFilter(rarities=held).apply(holdings.copies)) == 1
    assert BinderFilter(rarities=other).apply(holdings.copies) == []


async def test_a_grade_filter_treats_ungraded_as_a_value(
    make_copy,
    load_holdings,
    player: Player,
) -> None:
    """
    `CopyGrade.UNGRADED` is how the filter, the icon registry and the sort
    all read a null grade, so "ungraded" is one of the values rather
    than a flag beside them.
    """
    ungraded = await make_copy("solo")
    mint     = await make_copy("trio", grade=CopyGrade.MINT)

    holdings = await load_holdings(player.id)
    none     = BinderFilter(grades=frozenset({CopyGrade.UNGRADED}))
    graded   = BinderFilter(grades=frozenset({CopyGrade.MINT}))

    assert tags(none.apply(holdings.copies))   == [ungraded.tag]
    assert tags(graded.apply(holdings.copies)) == [mint.tag]


async def test_primary_and_variant_prints_are_told_apart(
    make_copy,
    load_holdings,
    player: Player,
) -> None:
    primary = await make_copy("trio")
    variant = await make_copy("trio_a")

    holdings = await load_holdings(player.id)
    rows     = holdings.copies

    primary_only  = BinderFilter(prints=BinderPrints.PRIMARY)
    variants_only = BinderFilter(prints=BinderPrints.VARIANTS)

    assert tags(primary_only.apply(rows))  == [primary.tag]
    assert tags(variants_only.apply(rows)) == [variant.tag]


async def test_duplicates_only_admits_prints_held_more_than_once(
    make_copy,
    load_holdings,
    player: Player,
) -> None:
    """
    The one dimension the catalog has no use for: a duplicate is a fact
    about the collection, not about the card. Counted over the rows
    handed in, so inside one expansion's scope a duplicate is a print
    held twice there.
    """
    await make_copy("solo")
    first  = await make_copy("trio_a")
    second = await make_copy("trio_a")

    holdings = await load_holdings(player.id)
    rows     = BinderFilter(prints=BinderPrints.DUPLICATES).apply(
        holdings.copies,
    )

    assert set(tags(rows)) == {first.tag, second.tag}


async def test_filters_narrow_before_the_order_sorts(
    make_copy,
    load_holdings,
    player: Player,
) -> None:
    """
    `CatalogOptions.apply` fixes that order in one place, so no page can
    do it the other way round. Sorting first and filtering after would
    give the same rows in the same order here, but the duplicates
    filter counts the rows it is handed — so running it over a sorted
    superset is a different question from running it over the subset.
    """
    await make_copy("solo")
    await make_copy("trio_a")
    await make_copy("trio_a")

    holdings = await load_holdings(player.id)
    options  = BinderOptions(
        filters = BinderFilter(prints=BinderPrints.DUPLICATES),
        order   = BinderOrder.OBTAINED_ASC,
    )
    rows = options.apply(holdings.copies)

    assert names(rows) == ["Trio", "Trio"]


# ── Reset ─────────────────────────────────────────────────────────────────────

def test_the_defaults_are_the_no_argument_constructor() -> None:
    """
    What the Reset button restores, and what the table checks before
    offering to reset at all.
    """
    assert BinderOptions() == BinderOptions.default()
    assert BinderOptions.default().is_default
    assert BinderOptions.default().is_empty


def test_a_filtered_options_set_is_neither_default_nor_empty() -> None:
    options = BinderOptions(filters=BinderFilter(search="solo"))

    assert not options.is_default
    assert not options.is_empty


def test_an_order_alone_is_not_a_filter() -> None:
    """
    Reset clears both, but the header's filter line reports only
    filters: an order is always in effect, so naming it there would say
    "filtered" about a table nothing was removed from.
    """
    options = BinderOptions(order=BinderOrder.OBTAINED_ASC)

    assert not options.is_default
    assert options.is_empty


def test_the_header_names_each_filter_in_effect() -> None:
    """
    The names and not the values. A line listing every chosen rarity
    and grade could run to several lines, and the page size is
    calculated against a header that does not.
    """
    filters = BinderFilter(
        search   = "solo",
        rarities = frozenset({CardRarity.TCG_COMMON}),
        prints   = BinderPrints.DUPLICATES,
    )

    assert filters.active == ("Search", "Rarity", "Duplicates only")
    assert BinderFilter().active == ()
