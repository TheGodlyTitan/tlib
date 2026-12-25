from __future__ import annotations
from typing import TYPE_CHECKING
import logging

import discord

from .base import PagedView
from ..pages.catalog import (
    CatalogMenuPage,
    SeriesCatalogPage,   SeriesCatalogOptions,
    ExpansionCatalogPage, ExpansionCatalogOptions,
    CardCatalogPage,      CardCatalogOptions,
    ExpansionSummaryPage,
    CardInfoPage,
    CardFinderPage,
)

if TYPE_CHECKING:
    from typing import Protocol
    from discord import ui
    from ..pages.base import Page
    from ..types import ServiceFactory
    from bot.icons import IconRegistry
    from lib.enums import SeriesCategory
    from lib.types import (
        ExpansionID,
        SeriesID,
        CardID,
    )
    from api.content import (
        ContentService,
        CardQuery,
        Expansion,
        Category,
        Catalog,
        Series,
        Card,
    )

    class WishlistCog(Protocol):
        """
        What the catalog needs of the wishlist to put a control on a
        card.

        Structural, so the wishlist satisfies it by having the method
        and never imports the catalog to say so. Resolved at runtime
        by name through `bot.get_cog`, which is why this type exists
        only for a checker.
        """

        def card_items(self, card: Card) -> list[ui.Item]: ...

    type WishlistHandle = WishlistCog | None


__all__ = (
    "CatalogView",
)


LOG = logging.getLogger(__name__)


class CatalogView(PagedView):
    """
    Navigation through the catalog: category → series → expansion → card.

    Holds the hierarchy as fields rather than a stack of page objects.
    Going deeper sets a field, going back clears the most specific one.
    That works because navigation only ever moves one level at a time, and
    it means "back" cannot disagree with what is on screen.

    Filters, sort orders and page numbers are kept per page type, separately
    from the hierarchy. Changing them therefore never affects what "back"
    resolves to, and a user who filters a set, opens a card and comes back
    finds their filter still applied.

    Sessions
    --------
    Every page here reads the catalog, and the view holds a *factory*
    rather than a service: each render opens one and closes it again,
    instead of one service being held open for the view's whole
    180-second lifetime. `_load` is where that happens, because
    `show_page` awaits it before rendering and `_current_page` is
    synchronous.

    What `_load` resolves lasts one render. The finder is the exception
    in shape rather than in lifetime: it holds its own rows and total
    because a find cannot be resolved synchronously, and a navigation
    that changes the query marks it with `_finder_stale`.

    The wishlist handle
    -------------------
    `wishlist` is the wishlist cog, or None when that extension is not
    loaded. The catalog never imports it: `CatalogCommands` resolves it
    by name through `bot.get_cog` and passes whatever it gets, so a
    wishlist that fails to load leaves the catalog working with one
    fewer button rather than failing to load itself. Defaulting to None
    is also what keeps every existing construction site unchanged.
    """

    def __init__(
        self,
        icons:    IconRegistry,
        catalog:  ServiceFactory[ContentService],
        *,
        wishlist: WishlistHandle = None,
        timeout:  float = 180.0,
    ) -> None:
        super().__init__(timeout=timeout)
        self._icons    = icons
        self._catalog  = catalog
        self._wishlist = wishlist

        # ── Hierarchy ─────────────────────────────────────────────────────
        #
        # IDs, not objects. An admin rebuild replaces the catalog while a
        # view is still open, so a held object would keep this view on
        # content the database no longer agrees with. `_load` resolves
        # whichever level is about to render into the slots beneath, and
        # clears them again on the next one, so nothing resolved here
        # outlives the catalog it came out of.
        self._category:  SeriesCategory | None = None
        self._series:    SeriesID | None       = None
        self._expansion: ExpansionID | None    = None
        self._card:      CardID | None         = None
        self._summary:   bool                  = False

        self._resolved_category:  Category | None  = None
        self._resolved_series:    Series | None    = None
        self._resolved_expansion: Expansion | None = None
        self._resolved_card:      Card | None      = None
        self._categories: tuple[Category, ...]     = ()

        # ── Options, per page ─────────────────────────────────────────────
        self._series_options:    SeriesCatalogOptions    = SeriesCatalogOptions.default()
        self._expansion_options: ExpansionCatalogOptions = ExpansionCatalogOptions.default()
        self._card_options:      CardCatalogOptions      = CardCatalogOptions.default()

        # ── Pages, per page ───────────────────────────────────────────────
        self._series_page:    int = 0
        self._expansion_page: int = 0
        self._card_page:      int = 0

        # ── Finder ────────────────────────────────────────────────────────
        #
        # `_finder_initial` is what the command asked for, kept so Reset
        # returns there rather than to an empty query — resetting a search
        # to "every card in the game" would be useless.
        self._finder_query:   CardQuery | None = None
        self._finder_initial: CardQuery | None = None
        self._finder_rows:    list[Card]       = []
        self._finder_total:   int              = 0
        self._finder_page:    int              = 0
        self._finder_stale:   bool             = False

    # ── Loading ───────────────────────────────────────────────────────────────

    async def _load(self) -> None:
        """
        Resolve whatever the next render reads, and nothing else.

        Runs inside `show_page`, after the interaction is answered and
        before `_current_page`, which is synchronous and so cannot open
        anything itself. Each render opens its own service and closes it
        again: a view lives for three minutes, and a service held across
        one would be answering off a catalog an admin rebuild has
        already replaced.
        """
        if self._finder_query is not None:
            await self._find()
            return

        async with self._catalog() as content:
            self._resolve(content.catalog)

    async def _find(self) -> None:
        """
        Fetch the current page of results, if a navigation asked.

        The find is answered out of the catalog, so the session this
        opens issues no statement. It is opened at all because the
        catalog is reached through a service.
        """
        if not self._finder_stale or self._finder_query is None:
            return

        self._finder_stale = False

        async with self._catalog() as content:
            cards, self._finder_total = content.find_cards(
                self._finder_query,
                page = self._finder_page,
                size = CardFinderPage.ROWS_PER_PAGE,
            )

        self._finder_rows = list(cards)

    def _resolve(self, catalog: Catalog) -> None:
        """
        Look up whichever level is current, most specific first.

        Only that one level, because only that one renders. A level the
        catalog no longer holds resolves to None, which is what
        `_current_page` reads as a rebuild having taken it.

        Parameters
        ----------
        catalog : `Catalog`
            The catalog as it stands for this render, never held past
            it.
        """
        self._categories         = catalog.category_list
        self._resolved_category  = None
        self._resolved_series    = None
        self._resolved_expansion = None
        self._resolved_card      = None

        if self._card is not None:
            self._resolved_card = catalog.card(self._card)
            return

        if self._expansion is not None:
            self._resolved_expansion = catalog.expansion(self._expansion)
            return

        if self._series is not None:
            self._resolved_series = catalog.series_by_id(self._series)
            return

        if self._category is not None:
            self._resolved_category = catalog.category(self._category)

    # ── Rendering ─────────────────────────────────────────────────────────────

    def _current_page(self) -> Page:
        """
        Build the page for the current state, most specific first.

        Order is the whole logic: a card is showing if one is set, otherwise
        a summary if asked for, otherwise the deepest level of the hierarchy
        that has been chosen.

        Reads what `_load` resolved rather than the catalog, so an ID that
        is set and resolved to nothing is one a rebuild took; see
        `_rebuilt_without`.

        Returns
        -------
        `Page`
            The page to render.
        """
        if self._finder_query is not None:
            return CardFinderPage(
                view    = self,
                icons   = self._icons,
                query   = self._finder_query,
                rows    = self._finder_rows,
                total   = self._finder_total,
                initial = self._finder_initial,
                page    = self._finder_page,
            )

        if self._card is not None:
            card = self._resolved_card

            if card is None:
                return self._rebuilt_without("card", self._card)

            return CardInfoPage(self, self._icons, card, self._wishlist)

        if self._expansion is not None:
            expansion = self._resolved_expansion

            if expansion is None:
                return self._rebuilt_without("expansion", self._expansion)

            if self._summary:
                return ExpansionSummaryPage(self, self._icons, expansion)

            return CardCatalogPage(
                view      = self,
                icons     = self._icons,
                expansion = expansion,
                options   = self._card_options,
                page      = self._card_page,
            )

        if self._series is not None:
            series = self._resolved_series

            if series is None:
                return self._rebuilt_without("series", self._series)

            return ExpansionCatalogPage(
                view    = self,
                icons   = self._icons,
                series  = series,
                options = self._expansion_options,
                page    = self._expansion_page,
            )

        if self._category is not None:
            category = self._resolved_category

            if category is None:
                return self._rebuilt_without("category", self._category)

            return SeriesCatalogPage(
                view     = self,
                icons    = self._icons,
                category = category,
                options  = self._series_options,
                page     = self._series_page,
            )

        return CatalogMenuPage(
            view       = self,
            icons      = self._icons,
            categories = self._categories,
        )

    def _rebuilt_without(
        self,
        level:     str,
        entity_id: str,
    ) -> CatalogMenuPage:
        """
        Drop the hierarchy and show the menu instead.

        Reached when an admin rebuild lands while this view is open and
        takes with it something the view was pointing at. The menu is the
        one page that cannot go stale, and showing it beats rendering an
        entity the database no longer holds.

        Parameters
        ----------
        level : `str`
            Which level went missing, for the record it leaves.
        entity_id : `str`
            The ID that no longer resolves.
        """
        LOG.info(
            "Catalog no longer holds %s %s; the open view fell back "
            "to the menu.",
            level,
            entity_id,
        )
        self._card      = None
        self._summary   = False
        self._expansion = None
        self._series    = None
        self._category  = None

        return CatalogMenuPage(
            view       = self,
            icons      = self._icons,
            categories = self._categories,
        )

    def _log(self, interaction: discord.Interaction, what: str, **detail) -> None:
        """Record a navigation step, with whatever identifies it."""
        user = interaction.user
        LOG.debug(
            "User %s (%s) %s%s",
            user.name,
            user.id,
            what,
            f" ({', '.join(f'{k}={v}' for k, v in detail.items())})" if detail else "",
        )

    # ── Catalog Menu ──────────────────────────────────────────────────────────

    async def go_catalog_menu(self, interaction: discord.Interaction) -> None:
        """Return to the root, clearing the whole hierarchy."""
        self._log(interaction, "opened the catalog menu")
        self._clear_finder()
        self._card      = None
        self._summary   = False
        self._expansion = None
        self._series    = None
        self._category  = None
        await self.show_page(interaction)

    # ── Series Catalog ────────────────────────────────────────────────────────

    async def go_series_catalog(
        self,
        interaction: discord.Interaction,
        category:    Category | None = None,
        *,
        options:     SeriesCatalogOptions | None = None,
    ) -> None:
        """
        Show a category's series.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction to respond to.
        category : `Category` | `None`
            The category to open. None keeps the current one, which is how
            "back" from the expansion list arrives here.
        options : `SeriesCatalogOptions` | `None`
            Filters to open with, for a command that named one. They become
            the page's ordinary options state — so the Options modal shows
            them as selected and Reset clears them, exactly as if the user
            had set them on the page. None keeps whatever is current.
        """
        self._clear_finder()

        if category is not None:
            self._category = category.type

        self._log(
            interaction,
            "opened the series catalog",
            category=self._category,
        )

        if options is not None:
            self._series_options = options
            self._series_page    = 0

        self._card      = None
        self._summary   = False
        self._expansion = None
        self._series    = None
        await self.show_page(interaction)

    async def set_series_catalog_page(
        self,
        interaction: discord.Interaction,
        page:        int,
    ) -> None:
        """Turn to another page of series."""
        self._series_page = page
        await self.show_page(interaction)

    async def update_series_catalog_options(
        self,
        interaction: discord.Interaction,
        options:     SeriesCatalogOptions | None = None,
    ) -> None:
        """
        Apply new series filters, returning to the first page.

        Page one, because page four of the old result set is very
        unlikely to exist in the new one, and landing on an empty page
        reads as a broken filter.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction to answer.
        options : `SeriesCatalogOptions` | `None`
            The filters to apply. None is the defaults, which is what
            the Reset button sends: it carries no payload, so one
            method serves both it and the Options modal.
        """
        self._series_options = options or SeriesCatalogOptions.default()
        self._series_page    = 0
        await self.show_page(interaction)

    # ── Expansion Catalog ─────────────────────────────────────────────────────

    async def go_expansion_catalog(
        self,
        interaction: discord.Interaction,
        series:      Series | None = None,
    ) -> None:
        """
        Show a series' expansions.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction to respond to.
        series : `Series` | `None`
            The series to open. None keeps the current one.
        """
        self._clear_finder()

        if series is not None:
            self._series = series.id

        self._log(
            interaction,
            "opened the expansion catalog",
            series=self._series,
        )

        self._card      = None
        self._summary   = False
        self._expansion = None
        await self.show_page(interaction)

    async def set_expansion_catalog_page(
        self,
        interaction: discord.Interaction,
        page:        int,
    ) -> None:
        """Turn to another page of expansions."""
        self._expansion_page = page
        await self.show_page(interaction)

    async def update_expansion_catalog_options(
        self,
        interaction: discord.Interaction,
        options:     ExpansionCatalogOptions | None = None,
    ) -> None:
        """
        Apply new expansion filters, returning to the first page.

        None is the defaults, which is what the Reset button sends.
        """
        self._expansion_options = (
            options or ExpansionCatalogOptions.default()
        )
        self._expansion_page = 0
        await self.show_page(interaction)

    # ── Card Catalog ──────────────────────────────────────────────────────────

    async def go_card_catalog(
        self,
        interaction: discord.Interaction,
        expansion:   Expansion | None = None,
    ) -> None:
        """
        Show an expansion's cards.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction to respond to.
        expansion : `Expansion` | `None`
            The expansion to open. None keeps the current one — which is
            how "back" from a card or a summary arrives here.
        """
        self._clear_finder()

        if expansion is not None:
            self._expansion = expansion.id

        self._log(
            interaction,
            "opened the card catalog",
            expansion=self._expansion,
        )

        self._card    = None
        self._summary = False
        await self.show_page(interaction)

    async def set_card_catalog_page(
        self,
        interaction: discord.Interaction,
        page:        int,
    ) -> None:
        """Turn to another page of cards."""
        self._card_page = page
        await self.show_page(interaction)

    async def update_card_catalog_options(
        self,
        interaction: discord.Interaction,
        options:     CardCatalogOptions | None = None,
    ) -> None:
        """
        Apply new card filters, returning to the first page.

        None is the defaults, which is what the Reset button sends.
        """
        self._card_options = options or CardCatalogOptions.default()
        self._card_page    = 0
        await self.show_page(interaction)

    # ── Expansion Summary ─────────────────────────────────────────────────────

    async def go_expansion_summary(
        self,
        interaction: discord.Interaction,
        expansion:   Expansion | None = None,
    ) -> None:
        """
        Show an expansion's summary.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction to respond to.
        expansion : `Expansion` | `None`
            The expansion to summarise. None keeps the current one.
        """
        self._clear_finder()

        if expansion is not None:
            self._expansion = expansion.id

        self._log(
            interaction,
            "opened the expansion summary",
            expansion=self._expansion,
        )

        self._card    = None
        self._summary = True
        await self.show_page(interaction)

    # ── Card Info ─────────────────────────────────────────────────────────────

    async def go_card_info(
        self,
        interaction: discord.Interaction,
        card:        Card,
    ) -> None:
        """
        Show one card in full.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction to respond to.
        card : `Card`
            The card to show.
        """
        self._log(interaction, "opened card info", card=card.id)
        self._card    = card.id
        self._summary = False
        await self.show_page(interaction)

    async def go_back_from_card(self, interaction: discord.Interaction) -> None:
        """
        Leave the card info page for wherever it was opened from.

        A card can be reached from an expansion's card list or from a search,
        and the two have different parents. Which one applies is decided by
        whether a finder query is still held — the state that got the user
        here is the state that takes them back.
        """
        self._card = None

        if self._finder_query is not None:
            await self.show_page(interaction)
            return

        await self.go_card_catalog(interaction)

    # ── Card Finder ───────────────────────────────────────────────────────────

    async def go_card_finder(
        self,
        interaction: discord.Interaction,
        query:       CardQuery,
    ) -> None:
        """
        Run a search and show its first page of results.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction to respond to.
        query : `CardQuery`
            The filters to search on.
        """
        self._log(interaction, "opened the card finder", filters=len(query.as_filters()))
        self._card            = None
        self._summary         = False
        self._finder_initial  = query
        self._finder_query    = query
        self._finder_page     = 0

        self._finder_stale = True
        await self.show_page(interaction)

    async def update_finder_query(
        self,
        interaction: discord.Interaction,
        query:       CardQuery,
    ) -> None:
        """
        Apply a refined search, returning to the first page of results.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction to respond to.
        query : `CardQuery`
            The new filters.
        """
        self._log(interaction, "refined the card finder")
        self._finder_query = query
        self._finder_page  = 0

        self._finder_stale = True
        await self.show_page(interaction)

    async def set_finder_page(
        self,
        interaction: discord.Interaction,
        page:        int,
    ) -> None:
        """
        Turn to another page of results.

        Unlike the browsing pages, this re-queries: the view holds one page
        of rows, not the whole result set.
        """
        self._finder_page = page
        self._finder_stale = True
        await self.show_page(interaction)

    def _clear_finder(self) -> None:
        """
        Drop the finder state.

        Called by every hierarchy navigation, so browsing out of a search
        leaves it behind rather than having the finder reappear the next
        time the view renders.
        """
        self._finder_query   = None
        self._finder_initial = None
        self._finder_rows    = []
        self._finder_total   = 0
        self._finder_page    = 0
        self._finder_stale   = False
