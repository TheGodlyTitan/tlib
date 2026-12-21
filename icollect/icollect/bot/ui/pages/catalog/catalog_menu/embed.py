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
    from api.content import Category


__all__ = (
    "CatalogMenuEmbed",
)


MENU_BLURB = " ".join([
    "Every card in the game lives here.",
    "Browse the `Official TCG`, the `Pocket TCG`, or community",
    "`Custom Cards`, and work your way down from a series to a",
    "single card.",
])


class CatalogMenuEmbed(Embed):
    """
    The catalog's front page: one field per category, with its totals.

    Counts come from each category's build-time stats rather than from
    walking its series, so rendering this is a handful of attribute reads
    no matter how large the catalog is.
    """

    def __init__(
        self,
        icons:      IconRegistry,
        categories: Sequence[Category],
    ) -> None:
        self._icons      = icons
        self._categories = categories

        super().__init__(
            description = self._build_description(),
            color       = Color.blurple(),
            timestamp   = utils.utcnow(),
        )

        self._build_fields()

    def _build_description(self) -> str:
        return (
            "**```Catalogue Menu```**\n"
            f"> -# *{MENU_BLURB}*\n\n"
            "\n"
        )

    def _build_fields(self) -> None:
        if not self._categories:
            self.add_field(
                name  = "​",
                value = "> -# *The catalog is empty.*",
            )
            return

        for category in self._categories:
            self.add_field(
                name   = f"{self._icons.get_category(category.type)}   {category.label}",
                value  = ">>> " + "\n".join(self._build_lines(category)),
                inline = True,
            )

    def _build_lines(self, category: Category) -> list[str]:
        series_icon = self._icons.get_ui("library_big")
        expansions_icon = self._icons.get_ui("book_image")
        cards_icon = self._icons.get_ui("playing_cards_fan")
        return [
            f"- {series_icon}  **Series: `{category.series_count}`**",
            f"- {expansions_icon}  **Expansions: `{category.expansion_count}`**",
            f"- {cards_icon}  **Cards: `{category.card_count}`**",
        ]
