"""
The `/catalog` commands over the booted catalog.

Every one of them opens a `CatalogView`, and the view resolves what it
renders in `_load` against whatever is published at that moment. These
drive the real cog the extension's own `setup` registered, so the
resolution, the render and the page each run production's code over the
shipped content tree.

`show_page` is real too: it defers, loads, renders and edits, which is
why a flow interaction carries an `edit_original_response` sink.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

import pytest
import pytest_asyncio
from discord import app_commands

from api.content import (
    ExpansionNotFoundError,
    CategoryNotFoundError,
    SeriesNotFoundError,
    CardNotFoundError,
)
from bot.ui.pages.catalog import (
    ExpansionCatalogPage,
    ExpansionSummaryPage,
    SeriesCatalogPage,
    CardCatalogPage,
    CatalogMenuPage,
    CardFinderPage,
    CardInfoPage,
)
from bot.embeds import CatalogNotFoundEmbed
from bot.cogs.catalog.commands import CatalogCommands
from bot.cogs import catalog as catalog_extension
from lib.enums import SeriesCategory

from tests.database.helpers import persist
from tests.database.factories import build_card

from .conftest import (
    load,
    run,
)

if TYPE_CHECKING:
    from api.content import Expansion
    from bot.ui.pages.base import Page
    from .conftest import (
        FlowInteraction,
        FakeBot,
        Env,
    )


# `flow` by hand, for the reason given in `test_boot.py`.
pytestmark = pytest.mark.flow


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def cog(bot: FakeBot) -> CatalogCommands:
    """
    The catalog cog, registered through its own `setup`.
    """
    return await load(catalog_extension, bot)


@pytest.fixture
def expansion(env: Env) -> Expansion:
    """
    One expansion out of the booted catalog, cards and all.
    """
    return next(item for item in env.catalog.expansion_list if item.cards)


# ── Browsing ──────────────────────────────────────────────────────────────────

async def test_the_menu_lists_every_category_the_catalog_holds(
    cog:         CatalogCommands,
    interaction: FlowInteraction,
    env:         Env,
) -> None:
    await run(CatalogCommands.catalog_menu, cog, interaction)

    page = rendered(interaction)

    assert isinstance(page, CatalogMenuPage)
    assert len(page._categories) == len(env.catalog.category_list)


async def test_series_opens_the_category_it_was_given(
    cog:         CatalogCommands,
    interaction: FlowInteraction,
    env:         Env,
) -> None:
    category = env.catalog.category_list[0]
    chosen   = app_commands.Choice(
        name  = category.label,
        value = category.type.value,
    )

    await run(
        CatalogCommands.catalog_series, cog, interaction, category=chosen,
    )

    page = rendered(interaction)

    assert isinstance(page, SeriesCatalogPage)
    assert page._category is env.catalog.category(category.type)


async def test_expansions_opens_the_series_it_was_given(
    cog:         CatalogCommands,
    interaction: FlowInteraction,
    env:         Env,
) -> None:
    series = env.catalog.series_list[0]

    await run(
        CatalogCommands.catalog_expansions, cog, interaction,
        series_id = series.id,
    )

    page = rendered(interaction)

    assert isinstance(page, ExpansionCatalogPage)
    assert page._series is env.catalog.series_by_id(series.id)


async def test_browse_opens_the_expansion_it_was_given(
    cog:         CatalogCommands,
    interaction: FlowInteraction,
    expansion:   Expansion,
    env:         Env,
) -> None:
    await run(
        CatalogCommands.catalog_browse, cog, interaction,
        expansion_id = expansion.id,
    )

    page = rendered(interaction)

    assert isinstance(page, CardCatalogPage)
    assert page._expansion is env.catalog.expansion(expansion.id)


async def test_summary_opens_the_expansions_totals(
    cog:         CatalogCommands,
    interaction: FlowInteraction,
    expansion:   Expansion,
) -> None:
    await run(
        CatalogCommands.catalog_summary, cog, interaction,
        expansion_id = expansion.id,
    )

    assert isinstance(rendered(interaction), ExpansionSummaryPage)


async def test_card_opens_the_card_it_was_given(
    cog:         CatalogCommands,
    interaction: FlowInteraction,
    expansion:   Expansion,
) -> None:
    card = expansion.cards[0]

    await run(
        CatalogCommands.catalog_card, cog, interaction, card_id=card.id,
    )

    page = rendered(interaction)

    assert isinstance(page, CardInfoPage)
    assert page._card is card


async def test_random_opens_a_card_the_booted_catalog_holds(
    cog:         CatalogCommands,
    interaction: FlowInteraction,
    env:         Env,
) -> None:
    await run(CatalogCommands.catalog_random, cog, interaction)

    page = rendered(interaction)

    assert isinstance(page, CardInfoPage)
    assert env.catalog.card(page._card.id) is page._card


# ── A Rebuild Under An Open View ──────────────────────────────────────────────

async def test_a_rebuild_leaves_an_open_view_on_the_newest_catalog(
    cog:         CatalogCommands,
    interaction: FlowInteraction,
    expansion:   Expansion,
    env:         Env,
) -> None:
    """
    The page is built out of whatever is published when it renders.

    Identity is what pins it: an equal `Expansion` would pass for a view
    still holding the object the command opened, which is the bug the
    held-IDs discipline closes.
    """
    await run(
        CatalogCommands.catalog_browse, cog, interaction,
        expansion_id = expansion.id,
    )
    view = interaction.edited[-1]["view"]

    rebuilt = await env.api.rebuild_catalog()
    await view.show_page(interaction)

    page = rendered(interaction)

    assert isinstance(page, CardCatalogPage)
    assert page._expansion is rebuilt.expansion(expansion.id)


# ── Finding ───────────────────────────────────────────────────────────────────

async def test_find_fills_a_page_out_of_the_matches_it_reports(
    cog:         CatalogCommands,
    interaction: FlowInteraction,
) -> None:
    await run(
        CatalogCommands.catalog_find, cog, interaction, name="pikachu",
    )

    page = rendered(interaction)

    assert isinstance(page, CardFinderPage)
    assert page._total > page.ROWS_PER_PAGE
    assert len(page._rows) == page.ROWS_PER_PAGE


async def test_a_finder_page_turn_brings_back_different_rows(
    cog:         CatalogCommands,
    interaction: FlowInteraction,
) -> None:
    await run(
        CatalogCommands.catalog_find, cog, interaction, name="pikachu",
    )
    view  = interaction.edited[-1]["view"]
    first = [card.id for card in rendered(interaction)._rows]

    await view.set_finder_page(interaction, 1)
    page = rendered(interaction)

    assert isinstance(page, CardFinderPage)
    assert [card.id for card in page._rows] != first


async def test_card_finder_page_buttons_and_embed_rendering(
    cog:         CatalogCommands,
    interaction: FlowInteraction,
    env:         Env,
) -> None:
    series = env.catalog.series_list[0]
    await run(
        CatalogCommands.catalog_find, cog, interaction, series_id=series.id,
    )

    page = rendered(interaction)
    assert isinstance(page, CardFinderPage)

    items = page.build_items()
    item_types = [type(item).__name__ for item in items]

    assert "ExitButton" in item_types
    assert "OptionsButton" in item_types
    assert item_types.index("ExitButton") < item_types.index("OptionsButton")

    embed = page.build_embed()
    desc = embed.description

    assert "Searching:" not in desc

    playing_cards_icon = page._icons.get_ui("playing_cards")
    assert f"{playing_cards_icon}  **Matches:**" in desc

    assert f"Series: `{series.name}`" in desc
    assert f"Series: `{series.id}`" not in desc

    longest_name = max(len(c.name) for c in page._rows)
    longest_set = max(len(c.set.name) for c in page._rows)
    for card in page._rows:
        expected_name = f"{card.name:<{longest_name}}"
        expected_set = f"{card.set.name:<{longest_set}}"
        assert f"**`{expected_name}`**" in desc
        assert f"*`{expected_set}`*" in desc


# ── Autocomplete ──────────────────────────────────────────────────────────────

async def test_series_autocomplete_suggests_the_series_it_names(
    cog:         CatalogCommands,
    interaction: FlowInteraction,
    env:         Env,
) -> None:
    series  = env.catalog.series_list[0]
    choices = await cog.series_autocomplete(interaction, series.name)

    assert series.id in {choice.value for choice in choices}


async def test_card_autocomplete_suggests_cards_by_name(
    cog:         CatalogCommands,
    interaction: FlowInteraction,
) -> None:
    choices = await cog.card_autocomplete(interaction, "pikachu")

    assert choices
    assert all("Pikachu" in choice.name for choice in choices)


# ── Not Found ─────────────────────────────────────────────────────────────────

# One `require_*` per entity, reached through the command that calls it.
# Nothing else drives the four of them over a real catalog, and a lookup
# wired to the wrong entity would still answer here if the error it
# raised were not asserted too.

async def test_an_unknown_card_id_refuses_with_the_not_found_embed(
    cog:         CatalogCommands,
    interaction: FlowInteraction,
    bot:         FakeBot,
) -> None:
    with pytest.raises(CardNotFoundError) as raised:
        await run(
            CatalogCommands.catalog_card, cog, interaction,
            card_id = "card_nobody_authored",
        )

    assert raised.value.in_database is False

    embed = CatalogNotFoundEmbed(
        icons       = bot.icons,
        entity_type = raised.value.label,
        entity_id   = raised.value.entity_id,
        in_database = raised.value.in_database,
    )
    assert "No card found matching" in embed.description


async def test_an_unknown_series_id_refuses_with_a_series_not_found(
    cog:         CatalogCommands,
    interaction: FlowInteraction,
) -> None:
    with pytest.raises(SeriesNotFoundError) as raised:
        await run(
            CatalogCommands.catalog_expansions, cog, interaction,
            series_id = "tcg_series_unreleased",
        )

    assert raised.value.in_database is False


async def test_an_unknown_expansion_id_refuses_on_browse_and_summary(
    cog:         CatalogCommands,
    interaction: FlowInteraction,
) -> None:
    with pytest.raises(ExpansionNotFoundError):
        await run(
            CatalogCommands.catalog_browse, cog, interaction,
            expansion_id = "exp_unreleased",
        )

    with pytest.raises(ExpansionNotFoundError):
        await run(
            CatalogCommands.catalog_summary, cog, interaction,
            expansion_id = "exp_unreleased",
        )


async def test_a_category_with_no_series_refuses_without_a_database_read(
    cog:         CatalogCommands,
    interaction: FlowInteraction,
    env:         Env,
) -> None:
    """
    The one lookup with no table behind it, so `in_database` can only
    ever be False. The shipped tree has no POCKET series.
    """
    empty = next(
        category
        for category in SeriesCategory
        if env.catalog.category(category) is None
    )
    chosen = app_commands.Choice(name=empty.label, value=empty.value)

    with pytest.raises(CategoryNotFoundError) as raised:
        await run(
            CatalogCommands.catalog_series, cog, interaction,
            category = chosen,
        )

    assert raised.value.in_database is False


async def test_a_card_synced_after_the_build_says_the_catalog_is_stale(
    cog:         CatalogCommands,
    interaction: FlowInteraction,
    expansion:   Expansion,
    bot:         FakeBot,
    env:         Env,
) -> None:
    """
    The other half of `in_database`, end to end.

    A row written after the catalog was built is the condition the
    embed's rebuild-pending line exists for, and the only way to reach
    it is to write one.
    """
    set_id = expansion.sets[0].id

    async with env.database.get_session() as session:
        unbuilt = build_card(set_id, name="Mew")
        await persist(session, unbuilt)
        await session.commit()

    with pytest.raises(CardNotFoundError) as raised:
        await run(
            CatalogCommands.catalog_card, cog, interaction,
            card_id = unbuilt.id,
        )

    assert raised.value.in_database is True

    embed = CatalogNotFoundEmbed(
        icons       = bot.icons,
        entity_type = raised.value.label,
        entity_id   = raised.value.entity_id,
        in_database = raised.value.in_database,
    )
    assert "It exists in the database" in embed.description


# ── Helpers ───────────────────────────────────────────────────────────────────

def rendered(interaction: FlowInteraction) -> Page:
    """
    The page the latest render built, off the view it rendered with.

    Rebuilt rather than captured, because a `Page` is not what
    `show_page` edits with: it sends the embed and the view, and the
    page is what the view made of its state a moment earlier.
    """
    return interaction.edited[-1]["view"]._current_page()
