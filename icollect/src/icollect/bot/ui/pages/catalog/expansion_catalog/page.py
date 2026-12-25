from __future__ import annotations
from typing import TYPE_CHECKING

from ....buttons import (
    OptionsButton,
    ResetButton,
    BackButton,
)
from ....selects import ExpansionSelect

from ..base import CatalogPage

from .embed   import ExpansionCatalogEmbed
from .options import ExpansionCatalogOptions
from .modal   import OptionsModal

if TYPE_CHECKING:
    import discord
    from bot.icons import IconRegistry
    from api.content import (
        Expansion,
        Series,
    )
    from ....views.catalog import CatalogView


__all__ = (
    "ExpansionCatalogPage",
)


class ExpansionCatalogPage(CatalogPage):
    """
    The expansions within a series, filtered, sorted and paged.

    Components
    ----------
    `ExpansionSelect`
    `BackButton`
    `ResetButton`
    `OptionsButton`
    """

    SELECT_ROW = 0
    BUTTON_ROW = 1

    def __init__(
        self,
        view:    CatalogView,
        icons:   IconRegistry,
        series:  Series,
        options: ExpansionCatalogOptions,
        page:    int = 0,
    ) -> None:
        super().__init__(view, icons, page)
        self._series  = series
        self._options = options

    # ── Rows ──────────────────────────────────────────────────────────────────

    def get_rows(self) -> list[Expansion]:
        """
        Return the series' expansions, filtered and ordered.

        Returns
        -------
        `list[Expansion]`
            Every matching expansion, across all pages.
        """
        return self._options.apply(self._series.expansions)

    # ── Build ─────────────────────────────────────────────────────────────────

    def build_embed(self) -> discord.Embed:
        return ExpansionCatalogEmbed(
            icons          = self._icons,
            series         = self._series,
            expansion_list = self.get_page_rows(),
            options        = self._options,
        )

    def build_items(self) -> list[discord.ui.Item]:
        rows   = self.get_page_rows()
        update = self._view.update_expansion_catalog_options
        items: list[discord.ui.Item] = []

        if rows:
            items.append(
                ExpansionSelect(
                    icons    = self._icons,
                    rows     = rows,
                    on_click = self._view.go_card_catalog,
                    row      = self.SELECT_ROW,
                )
            )

        items.append(
            BackButton(
                icons    = self._icons,
                on_click = self._view.go_series_catalog,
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
                    expansion_list  = rows,
                    current_options = self._options,
                    on_submit       = update,
                ),
            )
        )

        return items + self.build_pagination_items(
            self._view.set_expansion_catalog_page,
        )
