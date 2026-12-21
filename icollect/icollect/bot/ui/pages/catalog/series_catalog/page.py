from __future__ import annotations
from typing import TYPE_CHECKING

from ....buttons import (
    OptionsButton,
    ResetButton,
    BackButton,
)
from ....selects import SeriesSelect

from ..base import CatalogPage

from .embed   import SeriesCatalogEmbed
from .options import SeriesCatalogOptions
from .modal   import OptionsModal

if TYPE_CHECKING:
    import discord
    from bot.icons import IconRegistry
    from api.content import (
        Category,
        Series,
    )
    from ....views.catalog import CatalogView


__all__ = (
    "SeriesCatalogPage",
)


class SeriesCatalogPage(CatalogPage):
    """
    The series within a category, filtered, sorted and paged.

    Rows come from the category's pre-flattened `series` tuple, so a
    page-turn is a slice rather than a query.

    Components
    ----------
    `SeriesSelect`
    `BackButton`
    `ResetButton`
    `OptionsButton`
    """

    SELECT_ROW = 0
    BUTTON_ROW = 1

    def __init__(
        self,
        view:     CatalogView,
        icons:    IconRegistry,
        category: Category,
        options:  SeriesCatalogOptions,
        page:     int = 0,
    ) -> None:
        super().__init__(view, icons, page)
        self._category = category
        self._options  = options

    # ── Rows ──────────────────────────────────────────────────────────────────

    def get_rows(self) -> list[Series]:
        """
        Return the category's series, filtered and ordered.

        Returns
        -------
        `list[Series]`
            Every matching series, across all pages.
        """
        return self._options.apply(self._category.series)

    # ── Build ─────────────────────────────────────────────────────────────────

    def build_embed(self) -> discord.Embed:
        return SeriesCatalogEmbed(
            icons       = self._icons,
            category    = self._category,
            series_list = self.get_page_rows(),
            options     = self._options,
        )

    def build_items(self) -> list[discord.ui.Item]:
        rows   = self.get_page_rows()
        update = self._view.update_series_catalog_options
        items: list[discord.ui.Item] = []

        if rows:
            items.append(
                SeriesSelect(
                    icons    = self._icons,
                    rows     = rows,
                    on_click = self._view.go_expansion_catalog,
                    row      = self.SELECT_ROW,
                )
            )

        items.append(
            BackButton(
                icons    = self._icons,
                on_click = self._view.go_catalog_menu,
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
                    series_list     = rows,
                    current_options = self._options,
                    on_submit       = update,
                ),
            )
        )

        return items + self.build_pagination_items(
            self._view.set_series_catalog_page,
        )
