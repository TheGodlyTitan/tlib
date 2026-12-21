from __future__ import annotations
from typing import TYPE_CHECKING

from ....buttons import (
    SummaryButton,
    OptionsButton,
    ResetButton,
    BackButton,
)
from ....selects import CardSelect

from ..base import CatalogPage

from .embed   import CardCatalogEmbed
from .options import CardCatalogOptions
from .modal   import OptionsModal

if TYPE_CHECKING:
    import discord
    from bot.icons import IconRegistry
    from api.content import (
        Expansion,
        Card,
    )
    from ....views.catalog import CatalogView


__all__ = (
    "CardCatalogPage",
)


class CardCatalogPage(CatalogPage):
    """
    The cards within an expansion, filtered, sorted and paged.

    Rows come from the expansion's pre-flattened `cards` tuple, which
    already spans every set beneath it — so browsing a multi-set expansion
    costs the same as browsing a single-set one, and filtering by set is a
    narrowing rather than a different query.

    Components
    ----------
    `CardSelect`
    `BackButton`
    `ResetButton`
    `OptionsButton`
    `SummaryButton`
    """

    SELECT_ROW = 0
    BUTTON_ROW = 1

    def __init__(
        self,
        view:      CatalogView,
        icons:     IconRegistry,
        expansion: Expansion,
        options:   CardCatalogOptions,
        page:      int = 0,
    ) -> None:
        super().__init__(view, icons, page)
        self._expansion = expansion
        self._options   = options

    # ── Rows ──────────────────────────────────────────────────────────────────

    def get_rows(self) -> list[Card]:
        """
        Return the expansion's cards, filtered and ordered.

        Returns
        -------
        `list[Card]`
            Every matching card, across all pages.
        """
        return self._options.apply(self._expansion.cards)

    # ── Build ─────────────────────────────────────────────────────────────────

    def build_embed(self) -> discord.Embed:
        return CardCatalogEmbed(
            icons     = self._icons,
            expansion = self._expansion,
            card_list = self.get_page_rows(),
            options   = self._options,
        )

    def build_items(self) -> list[discord.ui.Item]:
        rows   = self.get_page_rows()
        update = self._view.update_card_catalog_options
        items: list[discord.ui.Item] = []

        if rows:
            items.append(
                CardSelect(
                    icons    = self._icons,
                    rows     = rows,
                    on_click = self._view.go_card_info,
                    row      = self.SELECT_ROW,
                )
            )

        items.append(
            BackButton(
                icons    = self._icons,
                on_click = self._view.go_expansion_catalog,
                row      = self.BUTTON_ROW,
            )
        )

        if not self._options.is_default:
            items.append(
                ResetButton(
                    icons    = self._icons,
                    on_click = update,
                    row      = self.BUTTON_ROW,
                )
            )

        items.append(
            OptionsButton(
                icons = self._icons,
                row   = self.BUTTON_ROW,
                modal = OptionsModal(
                    icons           = self._icons,
                    expansion       = self._expansion,
                    card_list       = rows,
                    current_options = self._options,
                    on_submit       = update,
                ),
            )
        )

        items.append(
            SummaryButton(
                icons    = self._icons,
                on_click = self._view.go_expansion_summary,
                row      = self.BUTTON_ROW,
            )
        )

        return items + self.build_pagination_items(
            self._view.set_card_catalog_page,
        )
