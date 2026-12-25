from __future__ import annotations
from typing import TYPE_CHECKING

from discord import ButtonStyle

from bot.embeds import GradingConfirmEmbed

from ...buttons import CallbackButton

from ..base import Page

if TYPE_CHECKING:
    import discord
    from bot.icons import IconRegistry
    from api.grading import PendingSubmission
    from ...views.grading import GradingView


__all__ = (
    "GradingConfirmPage",
)


class GradingConfirmPage(Page):
    """
    The quote for one copy, over the two things a player can do with
    it.

    The screen that exists so no currency moves before its figure is
    on screen. Reached only from a `resolve` that succeeded: a refusal
    answers the modal with the error embed and leaves the view on
    `HOME`, so this page never has to render an absent quote.

    Components
    ----------
    Cancel, which clears the quote and returns to the board
    Confirm, which calls `submit`

    The Confirm button is green and says what it costs
    --------------------------------------------------
    The figure is in the embed above it too. It is on the label as well
    because a player reading a button is deciding, and a button that
    says only "Confirm" asks them to remember a number from the line
    above it.
    """

    BUTTON_ROW = 0

    def __init__(
        self,
        view:    GradingView,
        icons:   IconRegistry,
        pending: PendingSubmission,
    ) -> None:
        self._view    = view
        self._icons   = icons
        self._pending = pending

    # ── Build ─────────────────────────────────────────────────────────────────

    def build_embed(self) -> discord.Embed:
        return GradingConfirmEmbed(self._icons, self._pending)

    def build_items(self) -> list[discord.ui.Item]:
        icons   = self._icons
        pending = self._pending

        return [
            CallbackButton(
                on_click = self._view.go_home,
                emoji    = icons.get_ui("arrow_left_line"),
                label    = "Cancel",
                style    = ButtonStyle.danger,
                row      = self.BUTTON_ROW,
            ),
            CallbackButton(
                on_click = self._view.confirm,
                emoji    = icons.get_currency(pending.currency),
                label    = f"Confirm — {pending.cost:,}",
                style    = ButtonStyle.success,
                row      = self.BUTTON_ROW,
            ),
        ]
