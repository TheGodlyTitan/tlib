from __future__ import annotations
from typing import TYPE_CHECKING

from ....buttons import (
    OptionsButton,
    ResetButton,
    ExitButton,
)
from ....selects import ResultSelect
from ....modals import RefineModal

from ..base import CatalogPage

from .embed import CardFinderEmbed

if TYPE_CHECKING:
    from typing import Sequence
    import discord
    from bot.icons import IconRegistry
    from api.content import (
        CardQuery,
        Card,
    )
    from ....views.catalog import CatalogView


__all__ = (
    "CardFinderPage",
)


class CardFinderPage(CatalogPage):
    """
    Search results from `/catalog find`, paged.

    The one page whose rows are picked by a database query rather than
    read straight off the catalog, and so the one page that does not hold
    its whole result set. The cards are catalog cards like everywhere
    else; the query only decides which of them. The view fetches a page
    at a time and hands it over along with the total, which is why
    `get_page_rows` and `total_rows` are overridden: the base class
    slices a full list, and there is no full list here.

    That is deliberate rather than incidental. A find can match tens of
    thousands of cards across every expansion, and materialising all of
    them to show 25 would be the wrong trade. The browsing pages page
    through a few hundred objects the catalog already holds, so they
    slice for free.

    No back button: a find is entered from a command with its own
    arguments, not from a level above it. `Refine` reopens the query and
    `Reset` clears it back to what the command asked for.

    Components
    ----------
    `ResultSelect`
    `OptionsButton` (refine)
    `ResetButton`
    `ExitButton`
    """

    SELECT_ROW = 0
    BUTTON_ROW = 1

    def __init__(
        self,
        view:      CatalogView,
        icons:     IconRegistry,
        query:     CardQuery,
        rows:      Sequence[Card],
        total:     int,
        initial:   CardQuery,
        page:      int = 0,
    ) -> None:
        super().__init__(view, icons, page)
        self._query   = query
        self._rows    = rows
        self._total   = total
        self._initial = initial

    # ── Rows ──────────────────────────────────────────────────────────────────

    def get_rows(self) -> list[Card]:
        """
        Return this page's rows.

        Unlike the browsing pages, this is one page's worth. The whole
        result set was never fetched.
        """
        return list(self._rows)

    def get_page_rows(self) -> list[Card]:
        """Return this page's rows. Already sliced by the query."""
        return list(self._rows)

    @property
    def total_rows(self) -> int:
        """How many cards matched in total, per the database."""
        return self._total

    # ── Build ─────────────────────────────────────────────────────────────────

    def build_embed(self) -> discord.Embed:
        return CardFinderEmbed(
            icons     = self._icons,
            query     = self._query,
            card_list = self._rows,
            total     = self._total,
        )

    def build_items(self) -> list[discord.ui.Item]:
        items: list[discord.ui.Item] = []

        if self._rows:
            items.append(
                ResultSelect(
                    icons    = self._icons,
                    rows     = self._rows,
                    on_click = self._on_card_select,
                    row      = self.SELECT_ROW,
                )
            )

        # Exit button first (left), then Options (right)
        items.append(ExitButton(icons=self._icons, row=self.BUTTON_ROW))

        items.append(
            OptionsButton(
                icons = self._icons,
                row   = self.BUTTON_ROW,
                modal = RefineModal(
                    icons     = self._icons,
                    query     = self._query,
                    on_submit = self._refine,
                ),
            )
        )

        if self._query != self._initial:
            items.append(
                ResetButton(
                    icons    = self._icons,
                    on_click = self._refine,
                    row      = self.BUTTON_ROW,
                )
            )

        return items + self.build_pagination_items(self._view.set_finder_page)

    # ── Navigation Callbacks ──────────────────────────────────────────────────

    async def _on_card_select(
        self,
        interaction: discord.Interaction,
        card:        Card,
    ) -> None:
        await self._view.go_card_info(interaction, card)

    async def _refine(
        self,
        interaction: discord.Interaction,
        query:       CardQuery | None = None,
    ) -> None:
        """
        Apply a refined query, or fall back to what the command
        asked for.

        Reset is this with no query, which is why the button takes it
        too: resetting a search to every card in the game would be
        useless, so both ends land on `_initial`.
        """
        await self._view.update_finder_query(
            interaction, query or self._initial,
        )
