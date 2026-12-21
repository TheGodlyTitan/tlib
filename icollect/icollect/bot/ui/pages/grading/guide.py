from __future__ import annotations
from typing import TYPE_CHECKING

from bot.embeds import GradingGuideEmbed

from ...buttons import BackButton

from ..base import Page

if TYPE_CHECKING:
    import discord
    from bot.icons import IconRegistry
    from ...views.grading import GradingView


__all__ = (
    "GradingGuidePage",
)


class GradingGuidePage(Page):
    """
    The grade scale, and a way back to the board.

    Takes the view and the icon registry, and no config. That is the
    enforcement of the one constraint the notes put on this page
    twice: a page handed no weight table cannot render a rate.

    Nothing on it depends on the board, so a guide opened over five
    running slots renders the same as one opened over an empty board.

    Components
    ----------
    `BackButton`, which returns to the board
    """

    BUTTON_ROW = 0

    def __init__(
        self,
        view:  GradingView,
        icons: IconRegistry,
    ) -> None:
        self._view  = view
        self._icons = icons

    # ── Build ─────────────────────────────────────────────────────────────────

    def build_embed(self) -> discord.Embed:
        return GradingGuideEmbed(self._icons)

    def build_items(self) -> list[discord.ui.Item]:
        return [
            BackButton(
                icons    = self._icons,
                on_click = self._view.go_home,
                row      = self.BUTTON_ROW,
            ),
        ]
