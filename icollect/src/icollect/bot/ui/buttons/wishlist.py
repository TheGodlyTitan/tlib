from __future__ import annotations
from typing import TYPE_CHECKING

from discord import (
    ButtonStyle,
    ui,
)

if TYPE_CHECKING:
    from discord import Interaction
    from bot.icons import IconRegistry
    from api.content import Card
    from ..types import (
        ButtonCallback,
        ItemCallback,
    )


__all__ = (
    "EditWishesButton",
    "WishlistButton",
)


class WishlistButton(ui.Button):
    """
    Opens the print picker for one card, from wherever the card is
    shown.

    Carries its card so the callback needs no lookup, and is labelled
    the same whether or not the player already wants something from
    this card. Reading their current wishes would need an await, and
    the method that builds a page's components is synchronous.

    Not a `CallbackButton`: that one passes only the interaction, and
    this has to pass the card too.

    Parameters
    ----------
    icons : `IconRegistry`
        Resolves the button emoji.
    card : `Card`
        The card this button was shown against.
    on_click : `ItemCallback[Card]`
        Called with the interaction and the card when clicked.
    row : `int` | `None`
        Component row placement.
    """

    def __init__(
        self,
        icons:    IconRegistry,
        card:     Card,
        on_click: ItemCallback[Card],
        row:      int | None = None,
    ) -> None:
        self._card     = card
        self._on_click = on_click

        super().__init__(
            label = "Wishlist",
            emoji = icons.get_ui("star"),
            style = ButtonStyle.secondary,
            row   = row,
        )

    async def callback(self, interaction: Interaction) -> None:
        await self._on_click(interaction, self._card)


class EditWishesButton(ui.Button):
    """
    Opens the control for dropping wishes.

    Does not change anything itself. One click would otherwise throw
    away a list a player spent twenty-five wishes building, so the
    modal behind this is where the work happens, and the tick that
    empties a list lives in there beside the wishes picked by name.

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
        self._on_click = on_click

        super().__init__(
            label = "Edit Wishlist",
            emoji = icons.get_ui("star_x"),
            style = ButtonStyle.secondary,
            row   = row,
        )

    async def callback(self, interaction: Interaction) -> None:
        await self._on_click(interaction)
