from __future__ import annotations
from typing import TYPE_CHECKING

from discord import (
    ButtonStyle, 
    ui
)


if TYPE_CHECKING:
    from discord import Interaction
    from ..types import ButtonCallback


__all__ = (
    "CallbackButton",
    "ModalButton",
)


class CallbackButton(ui.Button):
    """
    Generic button that invokes a callback with the interaction on
    click. Covers any button whose only job is "do this one thing" —
    back navigation, resetting options, or similar single-action
    buttons with no payload beyond the interaction itself.
    """

    def __init__(
        self,
        on_click: ButtonCallback,
        emoji:    str,
        label:    str | None  = None,
        style:    ButtonStyle = ButtonStyle.secondary,
        row:      int | None  = None,
    ) -> None:
        super().__init__(label=label, style=style, emoji=emoji, row=row)
        self._on_click = on_click

    async def callback(self, interaction: Interaction) -> None:
        await self._on_click(interaction)
        
        
class ModalButton(ui.Button):
    """
    Generic button that opens a given modal on click.
    """

    def __init__(
        self,
        modal:    ui.Modal,
        emoji:    str | None  = None,
        label:    str | None  = None,
        style:    ButtonStyle = ButtonStyle.secondary,
        row:      int | None  = None,
        disabled: bool        = False,
    ) -> None:
        self._modal = modal

        super().__init__(
            label    = label,
            style    = style,
            emoji    = emoji,
            row      = row,
            disabled = disabled,
        )

    async def callback(self, interaction: Interaction) -> None:
        await interaction.response.send_modal(self._modal)