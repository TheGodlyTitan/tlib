from __future__ import annotations
from typing import TYPE_CHECKING
import logging

from .base import PagedView
from ..pages.wishlist import WishlistPage
from ..modals import EditWishesModal

if TYPE_CHECKING:
    import discord
    from discord import Member, User
    from lib.types import PrintID
    from bot.icons import IconRegistry
    from ..types import (
        ServiceFactory,
        ButtonCallback,
        ItemCallback,
    )
    from api.content import Print, Card
    from api.wishlist import (
        WishlistSnapshot,
        WishlistService,
    )


__all__ = (
    "WishlistView",
)


LOG = logging.getLogger(__name__)


class WishlistView(PagedView):
    """
    A player's own wishlist, with the controls to navigate and edit
    it.

    Sent only to the owner. Somebody else's wishlist is a bare embed,
    because every control here either writes or opens a page built for
    the person reading it.

    Where each half of an edit happens
    ----------------------------------
    The select opens a wish's card, where the print picker already
    lists every print of it and reconciles the whole card in one
    submit. That is the control that adds and swaps, and it lands the
    player somewhere they can see the card.

    Dropping is the half no card page can reach across, because
    emptying a list means touching twenty-five cards.
    `EditWishesModal` carries both ends of it, so one submit removes
    the wishes named in it or clears the lot.

    A write defers before it writes
    -------------------------------
    `show_page` answers the interaction for a navigation, but
    `apply_edit` writes first and renders afterwards, so it
    acknowledges the interaction itself. `_load` is not where a write
    belongs: it runs on every render.

    Sessions
    --------
    Holds a service *factory* rather than a service, matching
    `CatalogView`: a view lives for three minutes while a player
    reads, and holding a connection open across that is what exhausts
    a pool. Each write opens a session, writes, and closes it again.
    """

    # `_snapshot` is a property on `ui.View` in discord.py 2.7, so the
    # held snapshot is `_wishes` rather than the obvious name.

    def __init__(
        self,
        service:  ServiceFactory[WishlistService],
        icons:    IconRegistry,
        snapshot: WishlistSnapshot,
        user:     User | Member,
        on_card:  ItemCallback[Card],
        on_back:  ButtonCallback,
        *,
        timeout:  float = 180.0,
    ) -> None:
        super().__init__(timeout=timeout)

        self._service = service
        self._icons   = icons
        self._wishes  = snapshot
        self._user    = user
        self._on_card = on_card
        self._on_back = on_back

    # ── Rendering ─────────────────────────────────────────────────────────────

    def _current_page(self) -> WishlistPage:
        """
        Resolve the page for the snapshot currently held.

        One page type, so the snapshot is the whole state.

        Returns
        -------
        `WishlistPage`
            The page to render.
        """
        return WishlistPage(
            view     = self,
            icons    = self._icons,
            snapshot = self._wishes,
            user     = self._user,
        )

    # ── The Cog's Controls ────────────────────────────────────────────────────

    @property
    def on_back(self) -> ButtonCallback:
        """Where Back goes, which the cog decided when it opened this."""
        return self._on_back

    # ── Navigation ────────────────────────────────────────────────────────────

    async def open_card(
        self,
        interaction: discord.Interaction,
        chosen:      Print,
    ) -> None:
        """
        Open the card behind a wish.

        Hands off to whatever the owning cog passed in, which is the
        catalog's card page. The wishlist does not render cards and
        does not import the extension that does.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The selection to answer.
        chosen : `Print`
            The wished print that was picked.
        """
        await self._on_card(interaction, chosen.card)

    async def open_editor(self, interaction: discord.Interaction) -> None:
        """
        Open the control for dropping wishes.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The click to answer, with the edit modal.
        """
        modal = EditWishesModal(
            icons     = self._icons,
            prints    = self._wishes.prints,
            on_submit = self.apply_edit,
        )
        await interaction.response.send_modal(modal)

    # ── Edits ─────────────────────────────────────────────────────────────────

    async def apply_edit(
        self,
        interaction: discord.Interaction,
        chosen:      list[PrintID],
        clear:       bool,
    ) -> None:
        """
        Write what the modal asked for, and redraw from what is left.

        A ticked box beats the selection, because a submit asking for
        the whole list has already asked for the wishes picked in it.
        Neither given is a submit that writes nothing, which is how a
        player backs out of the modal without dismissing it.

        Reloads rather than editing the snapshot in memory, so the page
        reflects the table even if something else wrote to it while
        this view was open.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The submit to answer.
        chosen : `list[PrintID]`
            The wishes picked for removal.
        clear : `bool`
            Whether the clear box was ticked.
        """
        player_id = self._wishes.player_id
        await self._defer(interaction)

        async with self._service() as service:
            if clear:
                await service.clear_wishes(player_id)
            elif chosen:
                await service.remove_wishes(player_id, chosen)

            self._wishes = await service.load(player_id)

        LOG.debug(
            "User %s (%s) left %d wish(es) on their list",
            self._user.name,
            player_id,
            self._wishes.count,
        )

        await self.show_page(interaction)
