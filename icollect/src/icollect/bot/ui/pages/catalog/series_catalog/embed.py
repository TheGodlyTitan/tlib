from __future__ import annotations
from typing import TYPE_CHECKING

from discord import (
    Embed,
    Color,
    utils,
)

if TYPE_CHECKING:
    from typing import Sequence
    from datetime import date
    from bot.icons import IconRegistry
    from api.content import (
        Category,
        Series,
    )
    from .options import SeriesCatalogOptions


__all__ = (
    "SeriesCatalogEmbed",
)


class SeriesCatalogEmbed(Embed):
    """
    One page of series within a category, as a table.

    Each row is mascot, era, release date and name. Names are padded to a
    fixed width inside a code span so the columns line up. Discord renders
    proportional text everywhere else, and an unaligned table of thirty
    rows is unreadable.
    """

    NAME_WIDTH = 25

    def __init__(
        self,
        icons:       IconRegistry,
        category:    Category,
        series_list: Sequence[Series],
        options:     SeriesCatalogOptions,
    ) -> None:
        self._icons       = icons
        self._category    = category
        self._series_list = series_list
        self._options     = options

        super().__init__(
            description = self._build_description(),
            color       = Color.blurple(),
            timestamp   = utils.utcnow(),
        )

    # ── Description ───────────────────────────────────────────────────────────

    def _build_description(self) -> str:
        category_icon = self._icons.get_category(self._category.type)
        order_icon    = self._icons.get_ui(self._options.order.icon)
        filter_icon   = self._icons.get_ui("funnel")
        return (
            "**```Series Catalog```**\n"
            f"> - {category_icon}  **Category:** `{self._category.label}`\n"
            f"> - {order_icon}  **Order By:** `{self._options.order.value}`\n"
            f"> - {filter_icon}  **Filters:** {self._build_filters()}\n"
            "\n"
            f"{self._build_table()}"
        )

    def _build_filters(self) -> str:
        filters = self._options.filters
        if filters.is_empty:
            return "`None`"
        return f"\n>   - Era: `{filters.era.full_label}`"

    # ── Table ─────────────────────────────────────────────────────────────────

    def _build_table(self) -> str:
        if not self._series_list:
            return "> -# *No series found.*\n"
        return "\n".join(self._build_row(series) for series in self._series_list)

    def _build_row(self, series: Series) -> str:
        name = f"{series.name:<{self.NAME_WIDTH}}"
        return (
            f"{self._icons.get_mascot(series.id)} "
            f"{self._icons.get_era(series.era)} "
            f"`{self._format_date(series.release_date)}` "
            f"**`{name}`**"
        )

    @staticmethod
    def _format_date(release_date: date | None) -> str:
        """Render a release date, or a placeholder of the same width."""
        if release_date is None:
            return "Unknown     "
        return release_date.strftime("%b %d, %Y")
