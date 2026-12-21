"""
The binder's front page: `BinderMenuPage` and `BinderMenuEmbed`.

What a player sees first. Two figures per series that are easy to
confuse and are asserted apart here: the bar and its percentage are
distinct cards held against the cards the series has, and the count
beside them is every copy held there.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

import pytest

from bot.embeds import (
    BinderMenuEmbed,
    text_bar,
)
from bot.ui import (
    BinderScopeSelect,
    BinderTablePage,
    BinderMenuPage,
    BinderScope,
    ExitButton,
    BackButton,
)

if TYPE_CHECKING:
    from typing import Awaitable, Callable
    from api.collection import CollectionHoldings
    from database.models import Player
    from .conftest import FakeBot, FakeInteraction


def rows(description: str) -> list[str]:
    """
    The table lines of a rendered front page, header excluded.

    The header's lines open `"> - "` with a space; the empty-table
    marker opens `"> -#"`, which is a row and has to survive this.
    """
    return [
        line for line in description.splitlines()
        if line and not line.startswith(("**", "> - "))
    ]


# ── The bar ───────────────────────────────────────────────────────────────────

@pytest.mark.parametrize(
    ("fraction", "drawn"),
    [
        (0.0,   "▱▱▱▱▱▱▱▱▱▱"),
        (0.5,   "▰▰▰▰▰▱▱▱▱▱"),
        (1.0,   "▰▰▰▰▰▰▰▰▰▰"),
        (0.001, "▰▱▱▱▱▱▱▱▱▱"),
        (-1.0,  "▱▱▱▱▱▱▱▱▱▱"),
        (2.0,   "▰▰▰▰▰▰▰▰▰▰"),
    ],
    ids = ["empty", "half", "full", "barely", "under", "over"],
)
def test_the_bar_is_drawn_to_the_fraction(fraction, drawn) -> None:
    """
    Clamped at both ends, and a non-zero fraction always draws a cell.

    `0.001` rounds to nothing, and an empty bar beside its own `0%`
    would be honest; beside a count of cards the player can see they
    hold, it reads as a bug instead.
    """
    assert text_bar(fraction, 10) == drawn
    assert len(text_bar(fraction, 10)) == 10


def test_the_bar_is_text_rather_than_the_emoji_one() -> None:
    """
    The emoji bar `ui.yml` carries costs up to 55 characters a cell, so
    a ten-cell one is 550 and eight of them do not fit in a
    4,096-character description. This is the whole reason two bars
    exist.
    """
    assert len(text_bar(0.5, 10)) * 8 < 4_096
    assert BinderMenuEmbed.BAR_WIDTH == 10


# ── Rows ──────────────────────────────────────────────────────────────────────

async def test_a_series_row_states_progress_and_what_is_held(
    make_copy,
    load_holdings,
    menu,
    player: Player,
) -> None:
    """
    The Vintage series has four cards across its two expansions, and
    the player holds one of them, twice.

    So the bar and the percentage read a quarter — one card of four —
    and the count reads 2, because a copy is a card as far as the
    player is concerned. The two figures differ on purpose, and
    neither of them discloses the four.
    """
    await make_copy("solo")
    await make_copy("solo")

    holdings = await load_holdings(player.id)
    series   = holdings.series[0]
    line     = rows(menu(holdings).build_embed().description)[0]

    assert (series.cards, series.series.card_count) == (1, 4)
    assert "`▰▰▱▱▱▱▱▱▱▱`" in line
    assert "` 25%`" in line
    assert "`x2`" in line
    assert "Vintage" in line
    assert "/4" not in line


async def test_a_series_held_in_full_reads_a_hundred_per_cent(
    make_copy,
    load_holdings,
    menu,
    player: Player,
) -> None:
    """The Modern series has one card, so one copy completes it."""
    await make_copy("modern")

    holdings = await load_holdings(player.id)
    line     = rows(menu(holdings).build_embed().description)[0]

    assert holdings.series[0].series.card_count == 1
    assert "`▰▰▰▰▰▰▰▰▰▰`" in line
    assert "`100%`" in line


async def test_the_name_column_is_padded_to_the_longest_on_the_page(
    make_copy,
    load_holdings,
    menu,
    player: Player,
) -> None:
    """
    One right edge for the column, whatever its longest name is.

    It was a fixed twenty characters, which padded "Vintage" out to
    thirteen spaces of nothing and let "HeartGold & SoulSilver" run two
    characters past the edge — so a page holding both had a count
    column that stepped sideways on one row.
    """
    await make_copy("solo")
    await make_copy("modern")

    holdings = await load_holdings(player.id)
    lines    = rows(menu(holdings).build_embed().description)
    names    = [
        line.split("**`")[1].split("`**")[0] for line in lines
    ]

    assert {name.strip() for name in names} == {"Vintage", "Modern"}
    assert len({len(name) for name in names}) == 1
    assert len(names[0]) == max(len(name.strip()) for name in names)


async def test_the_header_states_the_collection_totals(
    make_copy,
    load_holdings,
    menu,
    player: Player,
) -> None:
    """
    Cards counts copies, not distinct cards: two Solos are two cards to
    the player holding them. Variants and Graded count the same copies
    again, by what makes each one worth naming.
    """
    from lib.enums import CopyGrade

    await make_copy("solo")
    await make_copy("solo")
    await make_copy("trio_a")
    await make_copy("modern", grade=CopyGrade.MINT)

    holdings    = await load_holdings(player.id)
    description = menu(holdings).build_embed().description

    assert "**Cards:** `4`" in description
    assert "**Variants:** `1`" in description
    assert "**Graded:** `1`" in description
    assert "**Newest:**" in description


async def test_only_series_the_player_holds_something_in_are_listed(
    make_copy,
    load_holdings,
    menu,
    player: Player,
) -> None:
    """
    A binder is not a checklist of the game. It is also what keeps the
    select from offering a scope that would open an empty table.
    """
    await make_copy("solo")

    holdings = await load_holdings(player.id)
    page     = menu(holdings)

    assert page.total_rows == 1
    assert len(rows(page.build_embed().description)) == 1


async def test_a_category_is_a_page_however_many_series_it_holds(
    make_copy,
    load_holdings,
    menu,
    player: Player,
) -> None:
    """
    No row count cuts a category in two. Both of the suite's series are
    Official TCG, so they share one page and the heading names it.

    The second and third categories have no content authored yet, which
    is why the count asserted here is one.
    """
    await make_copy("solo")
    await make_copy("modern")

    holdings    = await load_holdings(player.id)
    page        = menu(holdings)
    description = page.build_embed().description

    assert page.total_pages == 1
    assert not page.needs_pagination
    assert len(rows(description)) == 2
    assert description.startswith("**```Binder - Official TCG```**")


async def test_an_empty_collection_says_so_rather_than_rendering_nothing(
    store,
    menu,
) -> None:
    from api.collection import CollectionHoldings

    holdings = CollectionHoldings.build((), store)

    assert rows(menu(holdings).build_embed().description) == [
        "> -# *No series found.*",
    ]
    assert "**Newest:** `Never`" in menu(holdings).build_embed().description


# ── Components ────────────────────────────────────────────────────────────────

async def test_the_select_offers_each_series_and_not_the_whole_collection(
    make_copy,
    load_holdings,
    menu,
    player: Player,
) -> None:
    """
    One option per series on the page, and nothing above them. The
    all-collection option opened a table spanning every category at
    once, which is the view this page replaces.
    """
    await make_copy("solo")
    await make_copy("modern")

    holdings = await load_holdings(player.id)
    items    = menu(holdings).build_items()
    select   = items[0]

    assert isinstance(select, BinderScopeSelect)
    assert [option.label for option in select.options] == [
        "Vintage Series", "Modern Series",
    ]


async def test_the_front_page_carries_an_exit_and_no_back(
    make_copy,
    load_holdings,
    menu,
    player: Player,
) -> None:
    """
    Exit closes the binder outright, and belongs here because this is
    the one screen with nothing above it to go back to.
    """
    await make_copy("solo")

    holdings = await load_holdings(player.id)
    items    = menu(holdings).build_items()
    kinds    = [type(item) for item in items]

    assert ExitButton in kinds
    assert BackButton not in kinds


async def test_the_table_carries_a_back_and_no_exit(
    make_copy,
    load_holdings,
    table,
    player: Player,
) -> None:
    await make_copy("solo")

    holdings = await load_holdings(player.id)
    items    = table(holdings).build_items()
    kinds    = [type(item) for item in items]

    assert BackButton in kinds
    assert ExitButton not in kinds


# ── Navigation ────────────────────────────────────────────────────────────────

async def test_opening_a_series_from_the_front_page_shows_the_table(
    make_copy,
    load_holdings,
    view,
    interaction: FakeInteraction,
) -> None:
    await make_copy("solo")
    await make_copy("modern")

    binder = await view(load_holdings, scope=None)
    series = binder.holdings.series[0].series

    assert isinstance(binder._current_page(), BinderMenuPage)

    await binder.go_scope(interaction, BinderScope(series=series))
    page = binder._current_page()

    assert isinstance(page, BinderTablePage)
    assert [row.card.name for row in binder._rows()] == ["Solo"]


async def test_opening_the_whole_collection_is_a_scope_not_the_menu(
    make_copy,
    load_holdings,
    view,
    interaction: FakeInteraction,
) -> None:
    """
    "Nothing chosen yet" and "chosen: everything" are different states,
    which is what lets one field carry both the scope and whether the
    table is showing at all.
    """
    await make_copy("solo")
    await make_copy("modern")

    binder = await view(load_holdings, scope=None)

    await binder.go_scope(interaction, BinderScope())

    assert isinstance(binder._current_page(), BinderTablePage)
    assert len(binder._rows()) == 2


async def test_back_from_the_table_returns_to_the_front_page(
    make_copy,
    load_holdings,
    view,
    interaction: FakeInteraction,
) -> None:
    await make_copy("solo")

    binder = await view(load_holdings)
    await binder.set_page(interaction, 1)

    await binder.go_menu(interaction)

    assert isinstance(binder._current_page(), BinderMenuPage)
    assert binder._scope is None
    assert binder._page == 0


async def test_back_to_the_front_page_clears_the_filters(
    make_copy,
    load_holdings,
    view,
    interaction: FakeInteraction,
) -> None:
    """
    They describe a table that is no longer on screen. A player who
    comes back out and opens another series does not expect a name
    search from the last one still narrowing it.
    """
    from bot.ui import BinderOptions, BinderFilter

    await make_copy("solo")
    await make_copy("modern")

    binder = await view(load_holdings)
    await binder.update_options(
        interaction,
        BinderOptions(filters=BinderFilter(search="solo")),
    )
    assert len(binder._rows()) == 1

    await binder.go_menu(interaction)
    await binder.go_scope(interaction, BinderScope())

    assert binder._options.is_default
    assert len(binder._rows()) == 2
