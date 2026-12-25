from __future__ import annotations
from typing import TYPE_CHECKING

from bot.embeds import WishlistEmbed

from .base import Page
from ..buttons import (
    EditWishesButton,
    CallbackButton,
)
from ..selects import WishEntrySelect

if TYPE_CHECKING:
    import discord
    from discord import (
        Member,
        User,
        ui,
    )
    from api.wishlist import WishlistSnapshot
    from bot.icons import IconRegistry
    from ..views.wishlist import WishlistView


__all__ = (
    "WishlistPage",
)


class WishlistPage(Page):
    """
    A player's own wishlist, with the controls to navigate and edit it.

    Only ever built for the owner, so the embed is always `is_self`.
    Somebody else's wishlist is a bare embed the cog sends directly,
    because every control here either writes or opens a page built for
    the person reading it.

    Components
    ----------
    `WishEntrySelect`
    `CallbackButton`, for Back
    `EditWishesButton`
    """

    SELECT_ROW = 0
    BUTTON_ROW = 1

    def __init__(
        self,
        view:     WishlistView,
        icons:    IconRegistry,
        snapshot: WishlistSnapshot,
        user:     User | Member,
    ) -> None:
        self._view   = view
        self._icons  = icons
        self._wishes = snapshot
        self._user   = user

    # ── Build ─────────────────────────────────────────────────────────────────

    def build_embed(self) -> discord.Embed:
        return WishlistEmbed(
            self._icons,
            self._wishes,
            self._user,
            is_self = True,
        )

    def build_items(self) -> list[ui.Item]:
        """
        Back always, and the two controls a list with wishes on it
        earns.

        An empty wishlist keeps only Back. A select with no options is
        rejected by Discord and there is nothing left to edit, but the
        way off a page does not depend on what is on it, so Back is
        added first and unconditionally.

        Returns
        -------
        `list[ui.Item]`
            Every component, in row order.
        """
        items: list[ui.Item] = [
            CallbackButton(
                on_click = self._view.on_back,
                emoji    = self._icons.get_ui("arrow_left_line"),
                label    = "Back",
                row      = self.BUTTON_ROW,
            ),
        ]

        if self._wishes.is_empty:
            return items

        items.append(
            WishEntrySelect(
                icons    = self._icons,
                rows     = self._wishes.prints,
                on_click = self._view.open_card,
                row      = self.SELECT_ROW,
            ),
        )
        items.append(
            EditWishesButton(
                icons    = self._icons,
                on_click = self._view.open_editor,
                row      = self.BUTTON_ROW,
            ),
        )
        return items
