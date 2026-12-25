from __future__ import annotations
from typing import TYPE_CHECKING
import logging

from discord import (
    ButtonStyle,
    NotFound,
    ui,
)

from .generics import CallbackButton

if TYPE_CHECKING:
    from discord import Interaction
    from bot.icons import IconRegistry
    from ..types import ButtonCallback


__all__ = (
    "BackButton",
    "ExitButton",
)


LOG = logging.getLogger(__name__)


class BackButton(CallbackButton):
    """
    Returns to the previous level of a view.

    Carries no navigation knowledge: each page passes the callback that
    means "back" for it. That is what lets one button serve six pages
    whose parents are all different.

    Parameters
    ----------
    icons : `IconRegistry`
        Resolves the button emoji.
    on_click : `ButtonCallback`
        Called with the interaction when the button is clicked.
    row : `int` | `None`
        Component row placement.
    """

    def __init__(
        self,
        icons:    IconRegistry,
        on_click: ButtonCallback,
        row:      int | None = None,
    ) -> None:
        super().__init__(
            on_click = on_click,
            emoji    = icons.get_ui("arrow_left_line"),
            label    = "Back",
            row      = row,
        )


class ExitButton(ui.Button):
    """
    Closes the view by deleting its message.

    Deletion rather than disabling every component: these views are
    ephemeral, and leaving a dead embed in the channel for the user to
    scroll past is worse than leaving nothing.

    Parameters
    ----------
    icons : `IconRegistry`
        Resolves the button emoji.
    label : `str` | `None`
        Button label. Defaults to "Exit".
    style : `ButtonStyle`
        Button style. Defaults to `ButtonStyle.danger`.
    row : `int` | `None`
        Component row placement.
    """

    def __init__(
        self,
        icons: IconRegistry,
        label: str | None  = "Exit",
        style: ButtonStyle = ButtonStyle.danger,
        row:   int | None  = None,
    ) -> None:
        super().__init__(
            label = label,
            style = style,
            emoji = icons.get_ui("square_arrow_right_exit"),
            row   = row,
        )

    async def callback(self, interaction: Interaction) -> None:
        user = interaction.user
        LOG.debug(
            "User %s (%s) closed %s.",
            user.name,
            user.id,
            type(self.view).__name__,
        )

        try:
            await interaction.response.defer()
            await interaction.delete_original_response()
        except NotFound:
            # Already gone — the user dismissed it, or the ephemeral
            # message expired. Nothing to close and nothing to report.
            pass
