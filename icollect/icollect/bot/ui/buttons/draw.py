from __future__ import annotations
from typing import TYPE_CHECKING

from discord import (
    ButtonStyle,
    ui,
)

from .generics import CallbackButton

if TYPE_CHECKING:
    from discord import Interaction
    from bot.icons import IconRegistry
    from lib.enums import PokeBall
    from ..types import (
        ButtonCallback,
        ItemCallback,
    )


__all__ = (
    "ChallengeButton",
    "RevealButton",
)


class RevealButton(CallbackButton):
    """
    Reveals a hidden draw result, then removes itself.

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
            emoji    = icons.get_ui("eye"),
            label    = "Reveal",
            style    = ButtonStyle.secondary,
            row      = row,
        )


class ChallengeButton(ui.Button):
    """
    One option in an anti-automation challenge.

    Carries the icon it represents and hands it back to the view on
    click. Deliberately *not* a `CallbackButton` with the answer baked
    into its style or label: nothing about this button says whether it
    is the right one, because that would put the answer in the payload
    the client already has.

    Every option looks identical — same style, no label — so the only
    way to tell them apart is the icon itself, which is what the
    challenge is testing.

    Parameters
    ----------
    icons : `IconRegistry`
        Resolves the button emoji.
    option : `PokeBall`
        The icon this option stands for.
    on_click : `ItemCallback[PokeBall]`
        Called with the interaction and the option when clicked.
    """

    def __init__(
        self,
        icons:    IconRegistry,
        option:   PokeBall,
        on_click: ItemCallback[PokeBall],
    ) -> None:
        self._option   = option
        self._on_click = on_click

        super().__init__(
            style = ButtonStyle.secondary,
            emoji = icons.get_pokeball(option),
        )

    async def callback(self, interaction: Interaction) -> None:
        await self._on_click(interaction, self._option)
