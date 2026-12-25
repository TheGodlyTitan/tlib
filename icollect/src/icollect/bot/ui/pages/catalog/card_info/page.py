from __future__ import annotations
from typing import TYPE_CHECKING

from ....buttons import BackButton
from ...base import Page

from .embed import CardInfoEmbed

if TYPE_CHECKING:
    import discord
    from bot.icons import IconRegistry
    from api.content import Card
    from ....views.catalog import CatalogView, WishlistHandle


__all__ = (
    "CardInfoPage",
)


class CardInfoPage(Page):
    """
    One card in full, with a back button to wherever it was opened from.

    Not a `CatalogPage`: there is nothing to paginate, and inheriting the
    row machinery would mean implementing `get_rows` to return a single
    card.

    Components
    ----------
    `BackButton`
    Whatever the wishlist extension contributes for this card, if it is
    loaded. See `build_items`.
    """

    def __init__(
        self,
        view:     CatalogView,
        icons:    IconRegistry,
        card:     Card,
        wishlist: WishlistHandle = None,
    ) -> None:
        self._view     = view
        self._icons    = icons
        self._card     = card
        self._wishlist = wishlist

    # ── Build ─────────────────────────────────────────────────────────────────

    def build_embed(self) -> discord.Embed:
        return CardInfoEmbed(icons=self._icons, card=self._card)

    def build_items(self) -> list[discord.ui.Item]:
        """
        The back button, plus whatever the wishlist offers for this
        card.

        The catalog asks and renders the answer. It does not know what
        the controls are, when they apply, or what they do, so a card
        nobody may wish for and a wishlist that failed to load both
        come back as an empty list and read the same here.
        """
        items: list[discord.ui.Item] = [
            BackButton(
                icons    = self._icons,
                on_click = self._view.go_back_from_card,
            ),
        ]

        if self._wishlist is not None:
            items.extend(self._wishlist.card_items(self._card))

        return items
