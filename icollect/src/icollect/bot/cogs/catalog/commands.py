from __future__ import annotations
from typing import TYPE_CHECKING

import logging
import random

from discord import app_commands
from discord.ext import commands
import discord

from bot.handler import resolve_response_embed
from bot.checks import defer
from bot.features import ExtensionGate

from lib.enums import (
    SeriesCategory,
    CardSupertype,
    CardEnergy,
    CardRarity,
    SeriesEra,
)

from api.content import CardQuery

from bot.ui import (
    SeriesCatalogOptions,
    SeriesCatalogFilter,
    CatalogView,
)

if TYPE_CHECKING:
    from bot import BotClient
    from api.content import Card


__all__ = (
    "CatalogCommands",
)


LOG = logging.getLogger(__name__)


# The wishlist cog's registered name. A literal rather than an import:
# importing the wishlist package here would couple the catalog's own
# load to it, and `ExtensionLoader` isolates per extension precisely so
# one failure does not spread. The wishlist's suite asserts it
# registers under this name.
WISHLIST_COG = "wishlist"


class CatalogCommands(
    ExtensionGate,
    commands.GroupCog,
    group_name        = "catalog",
    group_description = "Browse all collectable pokemon cards.",
):
    """
    The `/catalog` command group.

    Every command opens the same `CatalogView` at a different depth, so a
    user who enters at a card can navigate up to its expansion and keep
    going. All responses are ephemeral: a catalog browse is a private
    session, not a message a channel needs to keep.

    Commands
    --------
    `/catalog menu`       the category list
    `/catalog series`     one category's series
    `/catalog expansions` one series' expansions
    `/catalog browse`     one expansion's cards
    `/catalog card`       one card in full
    `/catalog summary`    one expansion's totals and rarity breakdown
    `/catalog find`       search every card by any combination of filters
    `/catalog random`     one card from the whole catalog, picked at random

    Every lookup is one `require_*` call on the content service. On a
    catalog miss it asks the database whether the ID exists at all, so the
    error can tell a typo apart from a catalog that has not been rebuilt
    since the content was synced.
    """

    # Enough choices to be useful, few enough to fit Discord's limit of 25.
    # CardRarity has far more members than that, so rarity is a string with
    # autocomplete instead.
    SUPERTYPE_CHOICES = [
        app_commands.Choice(name=supertype.label, value=supertype.name)
        for supertype in CardSupertype
    ]
    ENERGY_CHOICES = [
        app_commands.Choice(name=energy.label, value=energy.name)
        for energy in CardEnergy
        if energy is not CardEnergy.NONE
    ]
    CATEGORY_CHOICES = [
        app_commands.Choice(name=category.label, value=category.value)
        for category in SeriesCategory
    ]
    ERA_CHOICES = [
        app_commands.Choice(name=era.full_label, value=era.value)
        for era in SeriesEra
    ]

    def __init__(self, bot: BotClient) -> None:
        self._bot   = bot
        self._icons = bot.icons

    # ── Wiring ────────────────────────────────────────────────────────────────

    def _view(self) -> CatalogView:
        """
        Build a fresh view. One per command invocation, never shared.

        The wishlist is resolved per invocation rather than held, so a
        toggle or a late load takes effect on the next command instead
        of on the next restart.
        """
        return CatalogView(
            icons    = self._icons,
            catalog  = self._bot.api.content,
            wishlist = self._bot.get_cog(WISHLIST_COG),
        )

    # ── Autocomplete ──────────────────────────────────────────────────────────
    #
    # Every autocomplete here answers out of the catalog. Discord allows
    # three seconds for a response and fires on each keystroke, so none of
    # these queries: opening the service takes no connection, and the reads
    # are index hits on the snapshot.

    async def series_autocomplete(
        self,
        interaction: discord.Interaction,
        current:     str,
    ) -> list[app_commands.Choice[str]]:
        async with self._bot.api.content() as content:
            matched = content.catalog.search_series(current)

        return [
            app_commands.Choice(name=series.name, value=series.id)
            for series in matched
        ]

    async def expansion_autocomplete(
        self,
        interaction: discord.Interaction,
        current:     str,
    ) -> list[app_commands.Choice[str]]:
        async with self._bot.api.content() as content:
            matched = content.catalog.search_expansions(current)

        return [
            app_commands.Choice(
                name  = f"{expansion.name} ({expansion.code})",
                value = expansion.id,
            )
            for expansion in matched
        ]

    async def card_autocomplete(
        self,
        interaction: discord.Interaction,
        current:     str,
    ) -> list[app_commands.Choice[str]]:
        async with self._bot.api.content() as content:
            matched = content.catalog.search_cards(current)

        return [
            app_commands.Choice(
                name  = f"{card.name} (#{card.number}) · {card.expansion.name}",
                value = card.id,
            )
            for card in matched
        ]

    async def artist_autocomplete(
        self,
        interaction: discord.Interaction,
        current:     str,
    ) -> list[app_commands.Choice[str]]:
        needle = current.casefold()

        async with self._bot.api.content() as content:
            index = content.catalog.cards_by_artist_index

        artists = sorted(
            artist
            for artist in index.keys
            if needle in artist.casefold()
        )
        return [
            app_commands.Choice(name=artist, value=artist)
            for artist in artists[:25]
        ]

    async def rarity_autocomplete(
        self,
        interaction: discord.Interaction,
        current:     str,
    ) -> list[app_commands.Choice[str]]:
        """
        Suggest rarities by label.

        An autocomplete rather than choices: `CardRarity` has many more
        members than the 25 a command may declare, and the list keeps
        growing as the game adds rarities.
        """
        needle = current.casefold()
        return [
            app_commands.Choice(name=rarity.label, value=rarity.value)
            for rarity in CardRarity
            if needle in rarity.label.casefold()
        ][:25]

    # ── /catalog menu ─────────────────────────────────────────────────────────

    @app_commands.command(
        name        = "menu",
        description = "Open the main catalog menu.",
    )
    @app_commands.checks.cooldown(1, 5.0)
    @defer(ephemeral=True)
    async def catalog_menu(self, interaction: discord.Interaction) -> None:
        await self._view().go_catalog_menu(interaction)

    # ── /catalog series ───────────────────────────────────────────────────────

    @app_commands.command(
        name        = "series",
        description = "Browse the series of a category.",
    )
    @app_commands.choices(category=CATEGORY_CHOICES, era=ERA_CHOICES)
    @app_commands.describe(
        category = "The category of series to view.",
        era      = "Only show series from this era.",
    )
    @app_commands.checks.cooldown(1, 5.0)
    @defer(ephemeral=True)
    async def catalog_series(
        self,
        interaction: discord.Interaction,
        category:    app_commands.Choice[str],
        era:         app_commands.Choice[int] | None = None,
    ) -> None:
        chosen_type = SeriesCategory(category.value)

        async with self._bot.api.content() as content:
            chosen = await content.require_category(chosen_type)

        # An era given on the command is the page's opening filter, not a
        # separate mode — so the Options modal shows it selected and Reset
        # clears it, exactly as if the user had set it on the page.
        options = None
        if era is not None:
            options = SeriesCatalogOptions(
                filters = SeriesCatalogFilter(era=SeriesEra(era.value)),
                order   = SeriesCatalogOptions.default().order,
            )

        await self._view().go_series_catalog(interaction, chosen, options=options)

    # ── /catalog expansions ───────────────────────────────────────────────────

    @app_commands.command(
        name        = "expansions",
        description = "Browse the expansions of a series.",
    )
    @app_commands.rename(series_id="series")
    @app_commands.describe(series_id="The series of expansions to view.")
    @app_commands.autocomplete(series_id=series_autocomplete)
    @app_commands.checks.cooldown(1, 5.0)
    @defer(ephemeral=True)
    async def catalog_expansions(
        self,
        interaction: discord.Interaction,
        series_id:   str,
    ) -> None:
        async with self._bot.api.content() as content:
            series = await content.require_series(series_id)

        await self._view().go_expansion_catalog(interaction, series)

    # ── /catalog browse ───────────────────────────────────────────────────────

    @app_commands.command(
        name        = "browse",
        description = "Browse the cards of an expansion.",
    )
    @app_commands.rename(expansion_id="expansion")
    @app_commands.describe(expansion_id="The expansion to view.")
    @app_commands.autocomplete(expansion_id=expansion_autocomplete)
    @app_commands.checks.cooldown(1, 5.0)
    @defer(ephemeral=True)
    async def catalog_browse(
        self,
        interaction:  discord.Interaction,
        expansion_id: str,
    ) -> None:
        async with self._bot.api.content() as content:
            expansion = await content.require_expansion(expansion_id)

        await self._view().go_card_catalog(interaction, expansion)

    # ── /catalog card ─────────────────────────────────────────────────────────

    @app_commands.command(
        name        = "card",
        description = "View a card and its printed variants.",
    )
    @app_commands.rename(card_id="card")
    @app_commands.describe(card_id="The card to view.")
    @app_commands.autocomplete(card_id=card_autocomplete)
    @app_commands.checks.cooldown(1, 5.0)
    @defer(ephemeral=True)
    async def catalog_card(
        self,
        interaction: discord.Interaction,
        card_id:     str,
    ) -> None:
        async with self._bot.api.content() as content:
            card = await content.require_card(card_id)

        await self._view().go_card_info(interaction, card)

    # ── /catalog summary ──────────────────────────────────────────────────────

    @app_commands.command(
        name        = "summary",
        description = "View an expansion's totals and rarity breakdown.",
    )
    @app_commands.rename(expansion_id="expansion")
    @app_commands.describe(expansion_id="The expansion to summarise.")
    @app_commands.autocomplete(expansion_id=expansion_autocomplete)
    @app_commands.checks.cooldown(1, 5.0)
    @defer(ephemeral=True)
    async def catalog_summary(
        self,
        interaction:  discord.Interaction,
        expansion_id: str,
    ) -> None:
        async with self._bot.api.content() as content:
            expansion = await content.require_expansion(expansion_id)

        await self._view().go_expansion_summary(interaction, expansion)

    # ── /catalog find ─────────────────────────────────────────────────────────

    @app_commands.command(
        name        = "find",
        description = "Search every card in the catalog.",
    )
    @app_commands.rename(
        expansion_id = "expansion",
        series_id    = "series",
    )
    @app_commands.describe(
        name         = "Part of a card's name.",
        artist       = "The illustrator credited on the card.",
        rarity       = "The card's rarity.",
        supertype    = "Pokémon, Trainer or Energy.",
        energy       = "The card's energy type.",
        pokedex      = "A Pokédex number the card features.",
        secrets      = "Whether to include, exclude or show only secret rares.",
        expansion_id = "Restrict the search to one expansion.",
        series_id    = "Restrict the search to one series.",
    )
    @app_commands.choices(supertype=SUPERTYPE_CHOICES, energy=ENERGY_CHOICES)
    @app_commands.autocomplete(
        artist       = artist_autocomplete,
        rarity       = rarity_autocomplete,
        expansion_id = expansion_autocomplete,
        series_id    = series_autocomplete,
    )
    @app_commands.checks.cooldown(1, 10.0)
    @defer(ephemeral=True)
    async def catalog_find(
        self,
        interaction:  discord.Interaction,
        name:         str | None = None,
        artist:       str | None = None,
        rarity:       str | None = None,
        supertype:    app_commands.Choice[str] | None = None,
        energy:       app_commands.Choice[str] | None = None,
        pokedex:      app_commands.Range[int, 1, 2000] | None = None,
        secrets:      bool | None = None,
        expansion_id: str | None = None,
        series_id:    str | None = None,
    ) -> None:
        query = CardQuery(
            name         = name,
            artist       = artist,
            rarity       = self._parse_rarity(rarity),
            supertype    = CardSupertype[supertype.value] if supertype else None,
            energy       = CardEnergy[energy.value] if energy else None,
            pokedex      = pokedex,
            secret       = secrets,
            expansion_id = expansion_id,
            series_id    = series_id,
        )

        await self._view().go_card_finder(interaction, query)

    @staticmethod
    def _parse_rarity(value: str | None) -> CardRarity | None:
        """
        Resolve a rarity from the autocomplete value.

        Tolerates a value typed by hand rather than picked: Discord sends
        whatever is in the box, so an unrecognised rarity is dropped instead
        of raising. Every other filter in the query still applies, which is
        a more useful outcome than an error.
        """
        if not value:
            return None
        try:
            return CardRarity(value)
        except ValueError:
            LOG.debug("Ignoring unrecognised rarity filter %r", value)
            return None

    # ── /catalog random ───────────────────────────────────────────────────────

    @app_commands.command(
        name        = "random",
        description = "View a random card from the catalog.",
    )
    @app_commands.checks.cooldown(1, 5.0)
    @defer(ephemeral=True)
    async def catalog_random(self, interaction: discord.Interaction) -> None:
        async with self._bot.api.content() as content:
            cards = content.catalog.card_list

        card = random.choice(cards)

        await self._view().go_card_info(interaction, card)

    # ── Entry Points For Other Extensions ─────────────────────────────────────

    async def open_card(
        self,
        interaction: discord.Interaction,
        card:        Card,
    ) -> None:
        """
        Open one card's page, from outside the catalog.

        The mirror of `WishlistCommands.card_items`: the wishlist
        resolves this cog by name through `bot.get_cog` and calls
        this, so neither extension imports the other. Takes a catalog
        card rather than an ID, because every caller is already
        holding one.

        Opens a fresh view, as every command here does. The page's
        Back button therefore walks up the catalog rather than
        returning to wherever the caller came from.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction to answer with the card page.
        card : `Card`
            The card to open.
        """
        await self._view().go_card_info(interaction, card)

    # ── Error Handling ────────────────────────────────────────────────────────

    async def cog_app_command_error(
        self,
        interaction: discord.Interaction,
        error:       app_commands.AppCommandError,
    ) -> None:
        """
        Answer a failed invocation with the embed that explains it,
        then take the answer back down.

        The browser's own replies expire, so its refusals do too rather
        than sitting in the channel after the view they belonged to has
        gone. That is the only reason this does not call
        `handle_command_error` like every other cog does.
        """
        embed = resolve_response_embed(interaction, error, self._icons)

        if embed is None:
            return

        webhook = await interaction.followup.send(embed=embed, wait=True)
        await webhook.delete(delay=15)
