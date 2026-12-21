"""
The copies table and the copy page: what a row says, how much of a
collection is in scope, and what fits in one embed.

The 4,096-character cap is the one thing here that fails in front of a
player rather than in a test: Discord rejects the whole embed, so the
binder would answer an interaction with nothing at all. The budget is
spent almost entirely on custom emoji, whose names this suite cannot
read from a live application, so `WideIcons` renders every icon at the
longest form Discord permits and the page is measured against that.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

import pytest

from lib.enums import (
    CardRarity,
    CopyGrade,
)
from api.collection import CollectionHoldings
from bot.embeds import BinderTableEmbed
from bot.ui import (
    BinderScopeSelect,
    BinderCopySelect,
    BinderTablePage,
    BinderOptions,
    BinderPrints,
    BinderFilter,
    BinderScope,
    BinderOrder,
    BinderView,
    CopyPage,
)

from .conftest import FakeIcons

if TYPE_CHECKING:
    from typing import Awaitable, Callable
    from database.models import Player
    from .conftest import FakeBot, FakeInteraction


# Discord's own limits, which this module exists to stay inside.
DESCRIPTION_CAP = 4_096
EMOJI_NAME_CAP  = 32

# Roughly what one row costs at the worst emoji length: three icons at
# 55 characters, the separators, the number, the padded name and the
# tag.
ROW_BUDGET = 221

# What a page of overlong collector numbers can add. A number is padded
# to four and "SWSH284" is seven, so three characters a row, and such a
# number widens its row rather than being cut — a truncated collector
# number identifies nothing.
NUMBER_OVERFLOW = 3


class WideIcons(FakeIcons):
    """
    Renders every icon as the longest emoji Discord will accept.

    `<:name:id>` with a 32-character name and a 19-digit snowflake is 55
    characters for one glyph, and a table row carries three of them.
    The real registry resolves names from the application rather than
    from `enums.yml`, so the suite cannot know how long they are; this
    answers the question the pessimistic way instead.
    """

    NAME      = "n" * EMOJI_NAME_CAP
    SNOWFLAKE = "9" * 19
    WIDEST    = f"<:{NAME}:{SNOWFLAKE}>"

    def get(self, key: str) -> str:
        return self.WIDEST

    def get_ui(self, key: str) -> str:
        return self.WIDEST

    def get_mascot(self, series_id: str) -> str:
        return self.WIDEST

    def get_expansion(self, expansion_id: str) -> str:
        return self.WIDEST

    def get_rarity(self, rarity) -> str:
        return self.WIDEST

    def get_enum(self, member) -> str:
        return self.WIDEST

    def get_grade(self, grade) -> str:
        return self.WIDEST

    def get_card(self, supertype, energy, subtypes) -> str:
        return self.WIDEST


# ── The character budget ──────────────────────────────────────────────────────

async def test_a_full_page_of_rows_fits_in_one_embed(
    make_copy,
    load_holdings,
    table,
    player: Player,
) -> None:
    """
    Fifteen rows at the worst emoji length Discord permits.

    The page size is chosen against this figure and nothing else, so it
    is asserted rather than reasoned about. A row over budget is not a
    cosmetic fault: the embed is rejected and the player sees no answer.
    """
    for _ in range(BinderTablePage.ROWS_PER_PAGE):
        await make_copy("trio_a")

    holdings = await load_holdings(player.id)
    page     = table(holdings, icons=WideIcons())
    embed    = page.build_embed()

    assert len(page.get_page_rows()) == BinderTablePage.ROWS_PER_PAGE
    assert len(embed.description) <= DESCRIPTION_CAP


async def test_a_page_holds_fifteen_rows(
    make_copy,
    load_holdings,
    table,
    player: Player,
) -> None:
    """
    Fifteen, which is what three icons leave inside the
    4,096-character cap with room for a page of overlong collector
    numbers. The figure moves with the icon count: one icon is three
    rows of the page.
    """
    for _ in range(BinderTablePage.ROWS_PER_PAGE + 1):
        await make_copy("solo")

    holdings = await load_holdings(player.id)
    page     = table(holdings)

    assert BinderTablePage.ROWS_PER_PAGE == 15
    assert len(page.get_page_rows()) == 15
    assert page.total_pages == 2


# ── Rows ──────────────────────────────────────────────────────────────────────

async def test_a_row_names_the_copy_it_stands_for(
    make_copy,
    load_holdings,
    table,
    player: Player,
) -> None:
    """
    The whole point of the rebuild. No page of the old walk could name
    a copy: the tag was stored on every copy issued and printed once,
    in a draw footer the player cannot return to.
    """
    copy = await make_copy("trio_a")

    holdings    = await load_holdings(player.id)
    description = table(holdings).build_embed().description

    assert f"(#{copy.tag})" in description
    assert "Trio [Holofoil]" in description
    assert "`#   4`" in description


async def test_a_row_leads_with_three_icons(
    make_copy,
    load_holdings,
    table,
    player:      Player,
) -> None:
    """
    Card type, rarity, grade — then the number, the name and the tag.

    The expansion symbol led the row for one revision and came off
    again: it cost 55 characters a row at worst case, which is four
    rows of the page, and the header already names the scope being
    browsed. The number carries no set total for the same reason — a
    total is only meaningful beside the set it counts, and the row does
    not name one.
    """
    await make_copy("solo")

    holdings = await load_holdings(player.id)
    row      = table(holdings).build_embed().description.splitlines()[-1]

    assert row.startswith(":card: :CardRarity/TCG_COMMON: :grade/NONE: ")
    assert "`#  20`" in row
    assert row.endswith("*`(#TAG00001)`*")
    assert ":expansion/" not in row


# ── Scope ─────────────────────────────────────────────────────────────────────

async def test_an_unscoped_table_shows_every_copy_in_the_collection(
    make_copy,
    load_holdings,
    view,
    player: Player,
) -> None:
    await make_copy("solo")
    await make_copy("modern")

    binder = await view(load_holdings)

    assert len(binder._rows()) == 2


async def test_scoping_to_a_series_drops_the_copies_outside_it(
    make_copy,
    load_holdings,
    view,
    catalog:     dict,
    interaction: FakeInteraction,
) -> None:
    await make_copy("solo")
    await make_copy("modern")

    binder = await view(load_holdings)
    series = binder.holdings.series[0].series

    await binder.go_scope(interaction, BinderScope(series=series))

    assert series.name == "Vintage"
    assert [row.card.name for row in binder._rows()] == ["Solo"]


async def test_scoping_to_an_expansion_drops_the_rest_of_the_series(
    make_copy,
    load_holdings,
    view,
    interaction: FakeInteraction,
) -> None:
    await make_copy("solo")
    await make_copy("jungle")

    binder    = await view(load_holdings)
    series    = binder.holdings.series[0].series
    expansion = binder.holdings.expansions(series.id)[1].expansion

    await binder.go_scope(
        interaction,
        BinderScope(series=series, expansion=expansion),
    )

    assert expansion.name == "Jungle"
    assert [row.card.name for row in binder._rows()] == ["Jungler"]


async def test_the_scope_select_offers_one_level_at_a_time(
    make_copy,
    load_holdings,
    table,
    player: Player,
) -> None:
    """
    The series held while showing everything, and that series'
    expansions once scoped to one.

    One level rather than every expansion in the game, because a select
    carries twenty-five options and the content runs to sixty-three
    expansions.

    No option for the whole collection, which this select used to
    carry. Widening belongs on the front page, which Back reaches and
    whose own select opens the collection whole; a control that both
    narrows and widens has to be read before it can be used.
    """
    await make_copy("solo")
    await make_copy("jungle")
    await make_copy("modern")

    holdings = await load_holdings(player.id)
    series   = holdings.series[0].series

    everything = table(holdings)._scope_rows()
    scoped     = table(holdings, scope=BinderScope(series=series))

    assert [scope.label for scope in everything] == ["Vintage", "Modern"]
    assert [scope.label for scope in scoped._scope_rows()] == [
        "Vintage", "Base", "Jungle",
    ]
    assert "All copies" not in [scope.label for scope in everything]


async def test_a_scoped_header_states_progress_against_the_total(
    make_copy,
    load_holdings,
    table,
    player: Player,
) -> None:
    """
    The completion figure the expansion rows of the old walk carried.

    An unscoped table has no denominator — a binder is not a checklist
    of the game — so scoping is what brings it back, which is the trade
    the flat table makes.
    """
    await make_copy("solo")

    holdings  = await load_holdings(player.id)
    expansion = holdings.series[0].series.expansions[0]
    scope     = BinderScope(
        series    = expansion.series,
        expansion = expansion,
    )

    unscoped = table(holdings).build_embed().description
    scoped   = table(holdings, scope=scope).build_embed().description

    assert "**Cards:** `1`\n" in unscoped
    assert "**Cards:** `1`/`3`" in scoped


# ── One copy ──────────────────────────────────────────────────────────────────

async def test_picking_a_copy_opens_that_copy(
    make_copy,
    load_holdings,
    view,
    interaction: FakeInteraction,
) -> None:
    await make_copy("solo")
    copy = await make_copy("trio")

    binder  = await view(load_holdings)
    holding = next(
        row for row in binder._rows() if row.copy.tag == copy.tag
    )

    await binder.go_copy(interaction, holding)
    page = binder._current_page()

    assert isinstance(page, CopyPage)
    assert f"[#{copy.tag}]" not in page.build_embed().description
    assert f"#{copy.tag}" in page.build_embed().description


async def test_next_and_previous_walk_the_rows_the_table_was_showing(
    make_copy,
    load_holdings,
    view,
    interaction: FakeInteraction,
) -> None:
    """
    Flipping through the copies of one card after a search is one click
    each, rather than a return trip through the select.
    """
    await make_copy("trio")
    await make_copy("trio")
    await make_copy("trio")

    binder = await view(load_holdings)
    rows   = binder._rows()

    await binder.go_copy_at(interaction, 2)
    assert binder._copy == rows[2].copy.tag

    await binder.go_copy_at(interaction, 1)
    assert binder._copy == rows[1].copy.tag


async def test_a_copy_the_player_no_longer_holds_falls_back_to_the_table(
    make_copy,
    load_holdings,
    view,
    interaction: FakeInteraction,
) -> None:
    """
    A copy is kept by tag rather than as an object, so a reload or a
    scope change can leave it pointing at nothing. The table is a page
    that always exists; a copy page over a missing row is not.
    """
    await make_copy("solo")

    binder = await view(load_holdings)
    await binder.go_copy(interaction, binder._rows()[0])

    binder._copy = "GONE1"

    assert isinstance(binder._current_page(), BinderTablePage)
    assert binder._copy is None


# ── Options on the table ──────────────────────────────────────────────────────

async def test_a_full_page_fits_with_every_filter_named_in_the_header(
    make_copy,
    load_holdings,
    table,
    player: Player,
) -> None:
    """
    The header grows by two lines once options exist, and by a filter
    line that names each one in effect.

    This is the real worst case for the description, so it is the one
    the page size has to clear: fifteen rows, the longest emoji Discord
    permits, and every filter dimension active at once.
    """
    for _ in range(BinderTablePage.ROWS_PER_PAGE):
        await make_copy("trio_a")

    holdings = await load_holdings(player.id)
    options  = BinderOptions(
        filters = BinderFilter(
            search   = "trio",
            rarities = frozenset({CardRarity.TCG_COMMON}),
            grades   = frozenset({CopyGrade.UNGRADED}),
            prints   = BinderPrints.DUPLICATES,
        ),
        order   = BinderOrder.GRADE_DESC,
    )

    page  = table(holdings, options=options, icons=WideIcons())
    embed = page.build_embed()

    assert len(page.get_page_rows()) == BinderTablePage.ROWS_PER_PAGE
    assert options.filters.active
    assert len(embed.description) <= DESCRIPTION_CAP

    # The slack left is bounded at both ends, which is the whole
    # arithmetic behind `ROWS_PER_PAGE` and the pair of figures to
    # re-run whenever a cell is added or removed.
    #
    # Above a page of overlong numbers, because those widen their rows
    # and this page's are all short. Below two rows, because the point
    # of the size is to fill the description rather than to sit well
    # inside it. One more row fits the measurement and is not taken:
    # the margin it leaves is smaller than the overflow above.
    slack = DESCRIPTION_CAP - len(embed.description)
    rows  = BinderTablePage.ROWS_PER_PAGE

    assert slack > rows * NUMBER_OVERFLOW
    assert slack < ROW_BUDGET * 2


async def test_the_header_states_the_order_and_the_filters(
    make_copy,
    load_holdings,
    table,
    player: Player,
) -> None:
    await make_copy("solo")

    holdings = await load_holdings(player.id)
    filtered = BinderOptions(filters=BinderFilter(search="solo"))

    plain  = table(holdings).build_embed().description
    narrow = table(holdings, options=filtered).build_embed().description

    assert "**Order By:** `Newest First`" in plain
    assert "**Filters:** `None`" in plain
    assert "**Filters:** `Search`" in narrow


async def test_reset_restores_the_defaults_and_the_first_page(
    make_copy,
    load_holdings,
    view,
    interaction: FakeInteraction,
) -> None:
    """
    What the Reset button sends is None, which is the defaults. The
    page goes back to the first because the one the player was on
    indexes a different list.
    """
    await make_copy("solo")
    await make_copy("jungle")

    binder = await view(load_holdings)

    await binder.update_options(
        interaction,
        BinderOptions(filters=BinderFilter(search="jung")),
    )
    assert len(binder._rows()) == 1

    await binder.update_options(interaction)

    assert binder._options.is_default
    assert len(binder._rows()) == 2
    assert binder._page == 0


async def test_a_filter_survives_a_scope_but_a_scope_clears_the_page(
    make_copy,
    load_holdings,
    view,
    interaction: FakeInteraction,
) -> None:
    """
    Scope and options answer different questions, so neither clears the
    other: a player who narrowed to one series and then searched a name
    meant to search within it.
    """
    await make_copy("solo")
    await make_copy("modern")

    binder = await view(load_holdings)
    series = binder.holdings.series[0].series

    await binder.update_options(
        interaction,
        BinderOptions(order=BinderOrder.OBTAINED_ASC),
    )
    await binder.go_scope(interaction, BinderScope(series=series))

    assert binder._options.order is BinderOrder.OBTAINED_ASC
    assert [row.card.name for row in binder._rows()] == ["Solo"]


async def test_the_scope_select_says_which_options_are_a_series(
    make_copy,
    load_holdings,
    bot:    FakeBot,
    player: Player,
) -> None:
    """
    A series and its expansions share one select, so "Neo" beside "Neo
    Genesis" does not say that picking the first widens to all three.

    Only on the option. The header and the placeholder name one scope
    at a time with nothing to be confused with.
    """
    await make_copy("solo")
    await make_copy("jungle")

    holdings = await load_holdings(player.id)
    series   = holdings.series[0].series
    scope    = BinderScope(series=series)

    select = BinderScopeSelect(
        icons    = bot.icons,
        rows     = [BinderScope(), scope, *(
            BinderScope(series=series, expansion=row.expansion)
            for row in holdings.expansions(series.id)
        )],
        on_click = None,
        holdings = holdings,
        current  = scope,
    )

    assert [option.label for option in select.options] == [
        "All Series", "Vintage Series", "Base", "Jungle",
    ]
    assert select.placeholder == "Scope: Vintage"

    # One copy in Jungle, so the units have to agree with the count —
    # and "copies" cannot come from `plural`, which would say "copys".
    assert select.options[3].description == "1/1 card · 1 copy"
    assert select.options[1].description == "2/4 cards · 2 copies"


async def test_the_copy_select_reads_as_the_row_does(
    make_copy,
    load_holdings,
    bot:    FakeBot,
    player: Player,
) -> None:
    """
    Number and print name as the label, so the option matches the cells
    a player was looking at when they reached for it. The tag leads the
    subtitle, because it is what tells two copies of one print apart
    and a list of five identical labels is unusable.
    """
    copy = await make_copy("trio_a")

    holdings = await load_holdings(player.id)
    select   = BinderCopySelect(
        icons    = bot.icons,
        rows     = holdings.copies,
        on_click = None,
    )
    option = select.options[0]

    assert option.label       == "#4 • Trio [Holofoil]"
    assert option.value       == copy.tag
    assert option.description == f"(#{copy.tag}) · Base · Ungraded"
