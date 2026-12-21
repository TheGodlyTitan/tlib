from __future__ import annotations
from typing import TYPE_CHECKING

from discord import (
    ButtonStyle,
    ui,
)

if TYPE_CHECKING:
    from discord import Interaction
    from bot.icons import IconRegistry
    from ..types import ItemCallback


__all__ = (
    "PreviousPageButton",
    "NextPageButton",
)


class PreviousPageButton(ui.Button):
    """
    Steps back one page.

    Knows its own current page and hands back the target, so the page it
    belongs to needs no arithmetic of its own. Disabled rather than hidden
    at the first page: the controls stay in the same place as a user pages
    through, which a disappearing button would not.
    """

    def __init__(
        self,
        icons:    IconRegistry,
        page:     int,
        on_click: ItemCallback[int],
        row:      int | None = None,
    ) -> None:
        self._page     = page
        self._on_click = on_click

        super().__init__(
            emoji    = icons.get_ui("step_back"),
            style    = ButtonStyle.primary,
            row      = row,
            disabled = page <= 0,
        )

    async def callback(self, interaction: Interaction) -> None:
        await self._on_click(interaction, self._page - 1)


class NextPageButton(ui.Button):
    """
    Steps forward one page. Disabled on the last page.
    """

    def __init__(
        self,
        icons:       IconRegistry,
        page:        int,
        total_pages: int,
        on_click:    ItemCallback[int],
        row:         int | None = None,
    ) -> None:
        self._page     = page
        self._on_click = on_click

        super().__init__(
            emoji    = icons.get_ui("step_forward"),
            style    = ButtonStyle.primary,
            row      = row,
            disabled = page >= total_pages - 1,
        )

    async def callback(self, interaction: Interaction) -> None:
        await self._on_click(interaction, self._page + 1)
