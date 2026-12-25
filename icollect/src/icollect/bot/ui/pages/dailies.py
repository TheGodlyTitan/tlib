from __future__ import annotations
from typing import TYPE_CHECKING

from discord import ButtonStyle

from bot.embeds import DailyBoardEmbed

from ..buttons import (
    CallbackButton,
    ExitButton,
)
from .base import Page

if TYPE_CHECKING:
    import discord
    from bot.icons import IconRegistry
    from api.dailies import DailyBoard
    from ..views.dailies import DailyView


__all__ = (
    "DailyHomePage",
)


class DailyHomePage(Page):
    """
    The month's attendance, and the one button that adds to it.

    Components
    ----------
    `ExitButton`
    Claim

    The Claim button is disabled once the day is claimed
    ----------------------------------------------------
    A button that always refuses teaches nothing. The embed under it
    says when the next claim opens instead, as a relative timestamp in
    the viewer's own zone, so a disabled control is answered on the
    same screen rather than by a refusal the player has to provoke.

    No Refresh, and nothing to refresh to
    -------------------------------------
    The grading board carries a countdown, so a slot finishes while
    the screen is open and only a re-read notices. Nothing here moves
    on its own: the next thing that can change this board is the
    player's own claim, and the view re-reads after one. A screen
    whose only state change is the press beside it does not need a
    button to ask again.
    """

    BUTTON_ROW = 0

    def __init__(
        self,
        view:  DailyView,
        icons: IconRegistry,
        board: DailyBoard,
    ) -> None:
        self._view  = view
        self._icons = icons
        self._board = board

    # ── Build ─────────────────────────────────────────────────────────────────

    def build_embed(self) -> discord.Embed:
        return DailyBoardEmbed(self._icons, self._board)

    def build_items(self) -> list[discord.ui.Item]:
        icons = self._icons

        claim = CallbackButton(
            on_click = self._view.claim,
            emoji    = icons.get_ui("gift"),
            label    = "Claim",
            style    = ButtonStyle.success,
            row      = self.BUTTON_ROW,
        )
        claim.disabled = self._board.claimed_today

        return [
            ExitButton(
                icons = icons,
                row   = self.BUTTON_ROW,
            ),
            claim,
        ]
