from __future__ import annotations
from typing import TYPE_CHECKING

from discord import ButtonStyle

from bot.embeds import GradingBoardEmbed

from ...buttons import (
    CallbackButton,
    ExitButton,
)
from ...selects import GradingSlotSelect

from ..base import Page

if TYPE_CHECKING:
    import discord
    from bot.icons import IconRegistry
    from api.grading import GradingBoard
    from ...views.grading import GradingView


__all__ = (
    "GradingHomePage",
)


class GradingHomePage(Page):
    """
    The board of slots, and the one control that acts on them.

    A `Page` rather than a `ListPage`: the row count is
    `api.grading.slots`, which `ICollectConfig` bounds at 25, so every
    slot fits on one screen and there is nothing to paginate.

    Components
    ----------
    `GradingSlotSelect`
    Refresh
    Guide
    History
    `ExitButton`

    Why Refresh is not an optimisation here
    ---------------------------------------
    The binder added the button because its view stopped reloading
    implicitly, and a refresh there buys freshness it could live
    without. Here it is the only way the page can become correct: the
    board carries a countdown, so a slot finishes while the screen is
    open and nothing tells the view. The notes do not list it, and
    without it a finished card reads as running until the player
    reopens the command.

    History is offered to a player with no claims
    ---------------------------------------------
    A button that disappears when there is nothing behind it is a
    button whose absence has to be explained, and the history page
    says what is missing better than a gap in a row of controls does.
    The wishlist takes the other line for its card button, returning
    nothing when no print is wishable, but that is a button that
    would always refuse where this one has a page to show.
    """

    SELECT_ROW = 0
    BUTTON_ROW = 1
    EXIT_ROW   = 2

    def __init__(
        self,
        view:  GradingView,
        icons: IconRegistry,
        board: GradingBoard,
    ) -> None:
        self._view  = view
        self._icons = icons
        self._board = board

    # ── Build ─────────────────────────────────────────────────────────────────

    def build_embed(self) -> discord.Embed:
        return GradingBoardEmbed(self._icons, self._board)

    def build_items(self) -> list[discord.ui.Item]:
        icons = self._icons

        return [
            GradingSlotSelect(
                icons    = icons,
                board    = self._board,
                on_click = self._view.act_on_slot,
                row      = self.SELECT_ROW,
            ),
            CallbackButton(
                on_click = self._view.refresh,
                emoji    = icons.get_ui("clock_arrow_up"),
                label    = "Refresh",
                row      = self.BUTTON_ROW,
            ),
            CallbackButton(
                on_click = self._view.go_guide,
                emoji    = icons.get_ui("book_open_text"),
                label    = "Guide",
                style    = ButtonStyle.primary,
                row      = self.BUTTON_ROW,
            ),
            CallbackButton(
                on_click = self._view.go_history,
                emoji    = icons.get_ui("archive"),
                label    = "History",
                style    = ButtonStyle.primary,
                row      = self.BUTTON_ROW,
            ),
            ExitButton(
                icons = icons,
                row   = self.EXIT_ROW,
            ),
        ]
