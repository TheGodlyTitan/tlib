"""
`find_cards`: the page, the total, and the filter translation.

The service hands the whole query to the snapshot and slices one page
out of the answer, so the slice and the translation are where a mistake
goes silent. An offset computed as anything but `page * size` repeats
or skips a card. A total taken from anything but the match describes
rows the page never held. And every key `as_filters` renders has to be
a keyword `Catalog.find_cards` accepts, which nothing but a real call
checks.

The find awaits nothing. It is a scan and a slice over a catalog
already in memory, and these calls are what hold it to that.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from api.content import (
    ContentService,
    CardQuery,
    Card,
)
from lib.enums import (
    CardSupertype,
    CardSubtypes,
    CardEnergy,
    CardRarity,
)

from tests.database.helpers import persist
from tests.database.factories import build_card

if TYPE_CHECKING:
    from database.types import AsyncSession


# ── Helpers ───────────────────────────────────────────────────────────────────

def names(rows: list) -> list[str]:
    """The card names in the order the page returned them."""
    return [row.name for row in rows]


# ── The Whole Catalog ─────────────────────────────────────────────────────────

async def test_an_empty_query_matches_every_card(
    content: ContentService,
    seeded:  dict,
) -> None:
    rows, total = content.find_cards(CardQuery(), size=25)

    assert total == 7
    assert len(rows) == 7


async def test_a_filter_matching_nothing_reports_zero_and_no_rows(
    content: ContentService,
    seeded:  dict,
) -> None:
    rows, total = content.find_cards(CardQuery(name="Mewtwo"))

    assert (rows, total) == ((), 0)


# ── Paging ────────────────────────────────────────────────────────────────────

async def test_the_page_size_caps_the_rows_but_not_the_total(
    content: ContentService,
    seeded:  dict,
) -> None:
    """
    The total describes the whole match and the rows describe one
    screen of it.

    A size that leaked into the count would report "page 1 of 1" over
    seven cards, and the pager would never offer the other four.
    """
    rows, total = content.find_cards(CardQuery(), size=3)

    assert total == 7
    assert len(rows) == 3


async def test_the_second_page_continues_where_the_first_stopped(
    content: ContentService,
    seeded:  dict,
) -> None:
    """
    An offset computed as anything but `page * size` either repeats a
    card across two pages or skips one between them, and both look like
    ordinary content to a reader paging through.
    """
    first, _  = content.find_cards(CardQuery(), page=0, size=3)
    second, _ = content.find_cards(CardQuery(), page=1, size=3)
    third, _  = content.find_cards(CardQuery(), page=2, size=3)

    assert names(first)  == ["Pikachu", "Raichu", "Bulbasaur"]
    assert names(second) == ["Charizard", "Secret Pikachu", "Potion"]
    assert names(third)  == ["Jolteon"]


async def test_a_page_past_the_end_is_empty_and_keeps_the_total(
    content: ContentService,
    seeded:  dict,
) -> None:
    rows, total = content.find_cards(CardQuery(), page=9, size=3)

    assert rows == ()
    assert total == 7


async def test_every_page_of_a_filtered_query_stays_inside_the_filter(
    content: ContentService,
    seeded:  dict,
) -> None:
    """
    The count and the page run the same clauses, so a filter dropped
    from one of the two shows up as a page wider than its own total.
    """
    query = CardQuery(artist="Atsuko")

    first, total  = content.find_cards(query, page=0, size=2)
    second, again = content.find_cards(query, page=1, size=2)

    assert total == again == 3
    assert names(first) == ["Pikachu", "Raichu"]
    assert names(second) == ["Secret Pikachu"]


# ── Catalog Resolution ────────────────────────────────────────────────────────

async def test_a_found_card_resolves_its_hierarchy_with_the_session_shut(
    content: ContentService,
    session: AsyncSession,
    seeded:  dict,
) -> None:
    """
    The chain is the point. A finder renders after its session has
    closed, so a returned row would raise on `set.expansion.series`
    rather than quietly issuing a query; a `Card` holds the whole
    hierarchy already.
    """
    cards, _ = content.find_cards(CardQuery(name="Pikachu"), size=1)
    await session.close()

    card = cards[0]

    assert isinstance(card, Card)
    assert card.set.name                  == "Base Set"
    assert card.set.expansion.name        == "Base"
    assert card.set.expansion.series.name == "Original"


async def test_a_row_missing_from_the_catalog_is_absent_from_both(
    content: ContentService,
    session: AsyncSession,
    seeded:  dict,
) -> None:
    """
    A card synced after the catalog was built is the condition
    `ContentNotFoundError.in_database` describes. The find reads the
    snapshot and nothing else, so the row is missing from the total for
    the same reason it is missing from the page, and a reader is never
    shown a count the rows cannot account for.
    """
    unbuilt = build_card(seeded["base"].id, name="Mew")
    await persist(session, unbuilt)

    cards, total = content.find_cards(CardQuery(), size=25)

    assert total == 7
    assert len(cards) == 7
    assert unbuilt.id not in {card.id for card in cards}


async def test_the_pages_together_account_for_the_whole_total(
    content: ContentService,
    session: AsyncSession,
    seeded:  dict,
) -> None:
    """
    What the dropped-row warning used to report, asserted instead of
    logged. A total counted apart from the rows could exceed everything
    paging hands back, and the only trace was a log record an operator
    had to go and read. One source for both means the pages add up,
    with a row in the database but not the snapshot counted by neither.
    """
    unbuilt = build_card(seeded["base"].id, name="Mew")
    await persist(session, unbuilt)

    _, total = content.find_cards(CardQuery(), size=3)

    collected: list[str] = []
    for page in range(total):
        rows, _ = content.find_cards(CardQuery(), page=page, size=3)
        if not rows:
            break
        collected.extend(row.id for row in rows)

    assert len(collected) == total
    assert len(set(collected)) == total
    assert unbuilt.id not in collected


# ── Filter Translation ────────────────────────────────────────────────────────

async def test_a_name_matches_a_case_insensitive_substring(
    content: ContentService,
    seeded:  dict,
) -> None:
    rows, total = content.find_cards(CardQuery(name="pika"))

    assert total == 2
    assert names(rows) == ["Pikachu", "Secret Pikachu"]


async def test_an_artist_is_matched_exactly_not_as_a_substring(
    content: ContentService,
    seeded:  dict,
) -> None:
    exact, _   = content.find_cards(CardQuery(artist="Ken"))
    partial, _ = content.find_cards(CardQuery(artist="Ke"))

    assert names(exact) == ["Potion", "Jolteon"]
    assert partial == ()


async def test_a_rarity_narrows_to_that_rarity_alone(
    content: ContentService,
    seeded:  dict,
) -> None:
    rows, total = content.find_cards(
        CardQuery(rarity=CardRarity.TCG_RARE),
    )

    assert total == 2
    assert names(rows) == ["Raichu", "Jolteon"]


async def test_a_supertype_narrows_to_that_supertype(
    content: ContentService,
    seeded:  dict,
) -> None:
    rows, _ = content.find_cards(
        CardQuery(supertype=CardSupertype.TRAINER),
    )

    assert names(rows) == ["Potion"]


async def test_an_energy_bitmask_matches_cards_sharing_any_type(
    content: ContentService,
    seeded:  dict,
) -> None:
    """
    A bitmask filter is an overlap, not an equality: asking for fire or
    grass returns both the fire card and the grass one.
    """
    rows, _ = content.find_cards(
        CardQuery(energy=CardEnergy.FIRE | CardEnergy.GRASS),
    )

    assert names(rows) == ["Bulbasaur", "Charizard"]


async def test_a_subtype_bitmask_matches_cards_sharing_any_subtype(
    content: ContentService,
    seeded:  dict,
) -> None:
    rows, _ = content.find_cards(CardQuery(subtypes=CardSubtypes.EX))

    assert names(rows) == ["Charizard"]


async def test_a_pokedex_number_matches_the_card_that_features_it(
    content: ContentService,
    seeded:  dict,
) -> None:
    rows, total = content.find_cards(CardQuery(pokedex=25))

    assert total == 1
    assert names(rows) == ["Pikachu"]


async def test_secret_is_a_tri_state_rather_than_a_switch(
    content: ContentService,
    seeded:  dict,
) -> None:
    """
    `False` is a filter and `None` is the absence of one.

    `as_filters` drops only None, so a `False` that were dropped
    alongside it would silently widen "ordinary cards" to every card —
    which reads as a working filter until someone counts the rows.
    """
    only, only_total       = content.find_cards(CardQuery(secret=True))
    without, without_total = content.find_cards(CardQuery(secret=False))
    both, both_total       = content.find_cards(CardQuery())

    assert (names(only), only_total) == (["Secret Pikachu"], 1)
    assert without_total == 6
    assert "Secret Pikachu" not in names(without)
    assert both_total == 7


# ── Hierarchy ─────────────────────────────────────────────────────────────────

async def test_a_set_filter_narrows_to_that_set(
    content: ContentService,
    seeded:  dict,
) -> None:
    rows, total = content.find_cards(
        CardQuery(set_id=seeded["jungle"].id),
    )

    assert total == 2
    assert names(rows) == ["Potion", "Jolteon"]


async def test_an_expansion_filter_reaches_cards_one_level_down(
    content: ContentService,
    seeded:  dict,
) -> None:
    rows, total = content.find_cards(
        CardQuery(expansion_id=seeded["old_expansion"].id),
    )

    assert total == 5
    assert "Potion" not in names(rows)


async def test_a_series_filter_reaches_cards_two_levels_down(
    content: ContentService,
    seeded:  dict,
) -> None:
    """
    A card knows only its set, so a series filter resolves through two
    subqueries. Nothing on the card itself would catch a filter that
    silently matched no rows.
    """
    rows, total = content.find_cards(
        CardQuery(series_id=seeded["modern"].id),
    )

    assert total == 2
    assert names(rows) == ["Potion", "Jolteon"]


async def test_combined_filters_are_anded_not_ored(
    content: ContentService,
    seeded:  dict,
) -> None:
    rows, total = content.find_cards(
        CardQuery(artist="Atsuko", rarity=CardRarity.TCG_COMMON),
    )

    assert total == 2
    assert names(rows) == ["Pikachu", "Secret Pikachu"]
