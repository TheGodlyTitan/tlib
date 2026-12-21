from __future__ import annotations
from typing import TYPE_CHECKING

from ....buttons import ExitButton
from ....selects import CategorySelect
from ...base import Page

from .embed import CatalogMenuEmbed

if TYPE_CHECKING:
    from typing import Sequence
    import discord
    from bot.icons import IconRegistry
    from api.content import Category
    from ....views.catalog import CatalogView


__all__ = (
    "CatalogMenuPage",
)


class CatalogMenuPage(Page):
    """
    The root of the catalog: pick a category to start browsing.

    The only page with no back button — there is nothing above it — and so
    the only one carrying the exit button.

    Components
    ----------
    `CategorySelect`
    `ExitButton`
    """

    SELECT_ROW = 0
    EXIT_ROW   = 1

    def __init__(
        self,
        view:       CatalogView,
        icons:      IconRegistry,
        categories: Sequence[Category],
    ) -> None:
        self._view       = view
        self._icons      = icons
        self._categories = categories

    # ── Build ─────────────────────────────────────────────────────────────────

    def build_embed(self) -> discord.Embed:
        return CatalogMenuEmbed(
            icons      = self._icons,
            categories = self._categories,
        )

    def build_items(self) -> list[discord.ui.Item]:
        items: list[discord.ui.Item] = []

        if self._categories:
            items.append(
                CategorySelect(
                    icons    = self._icons,
                    rows     = self._categories,
                    on_click = self._view.go_series_catalog,
                    row      = self.SELECT_ROW,
                )
            )

        items.append(ExitButton(icons=self._icons, row=self.EXIT_ROW))
        return items
