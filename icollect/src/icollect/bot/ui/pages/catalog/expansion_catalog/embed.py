from __future__ import annotations
from typing import TYPE_CHECKING

from discord import (
    Embed,
    Color,
    utils,
)

if TYPE_CHECKING:
    from typing import Sequence
    from bot.icons import IconRegistry
    from api.content import (
        Expansion,
        Series,
    )
    from .options import ExpansionCatalogOptions


__all__ = (
    "ExpansionCatalogEmbed",
)


class ExpansionCatalogEmbed(Embed):
    """
    One page of expansions within a series, as a table.

    Each row is the expansion's icon, name and code. Names are padded to a
    fixed width inside a code span so the codes line up.
    """

    NAME_WIDTH = 25

    def __init__(
        self,
        icons:          IconRegistry,
        series:         Series,
        expansion_list: Sequence[Expansion],
        options:        ExpansionCatalogOptions,
    ) -> None:
        self._icons          = icons
        self._series         = series
        self._expansion_list = expansion_list
        self._options        = options

        super().__init__(
            description = self._build_description(),
            color       = Color.blurple(),
            timestamp   = utils.utcnow(),
        )

    # ── Description ───────────────────────────────────────────────────────────

    def _build_description(self) -> str:
        series_icon = self._icons.get_mascot(self._series.id)
        order_icon  = self._icons.get_ui(self._options.order.icon)
        filter_icon = self._icons.get_ui("funnel")
        return (
            "**```Expansion Catalog```**\n"
            f"> - {series_icon}  **Series:** `{self._series.name}`\n"
            f"> - {order_icon}  **Order By:** `{self._options.order.value}`\n"
            f"> - {filter_icon}  **Filters:** {self._build_filters()}\n"
            "\n"
            f"{self._build_table()}"
        )

    def _build_filters(self) -> str:
        filters = self._options.filters
        if filters.is_empty:
            return "`None`"

        lines = []
        if filters.expansion_type is not None:
            lines.append(f">   - Type: `{filters.expansion_type.label}`")
        if filters.subsets is not None:
            lines.append(f">   - `Subsets only`")

        return "\n" + "\n".join(lines)

    # ── Table ─────────────────────────────────────────────────────────────────

    def _build_table(self) -> str:
        if not self._expansion_list:
            return "> -# *No expansions found.*\n"
        return "\n".join(
            self._build_row(expansion) for expansion in self._expansion_list
        )

    def _build_row(self, expansion: Expansion) -> str:
        name = f"{expansion.name:<{self.NAME_WIDTH}}"
        return (
            f"{self._icons.get_expansion(expansion.id)} "
            f"**`{name}`** "
            f"*`({expansion.code})`*"
        )
