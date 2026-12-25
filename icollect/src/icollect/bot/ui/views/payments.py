from __future__ import annotations
from typing import TYPE_CHECKING

from .base import PagedView

from ..pages.payments import TransactionsPage

if TYPE_CHECKING:
    from typing import Sequence
    import discord
    from database.models import PaymentHistory
    from bot.icons import IconRegistry


__all__ = (
    "TransactionsView",
)


class TransactionsView(PagedView):
    """
    A player paging through their own transactions.

    One page type and one piece of state, the page number, so there is
    no navigation here beyond turning a page. `TransactionsPage` builds
    the embed and the controls; this holds the rows they are built
    from.

    Read once, paged in memory
    --------------------------
    The entries are handed in by the cog, which read them before the
    view existed, and no page turn goes back to the database. A
    history is a log of things that already happened, so a page turn
    has nothing newer to find: a payment landing while the view is
    open appears the next time the command is invoked. The binder pays
    for a reload between levels because a count can move; this cannot.

    It also means the view holds no session and no service, so nothing
    is kept open for the three minutes a player might read for.

    One player, start to finish
    ---------------------------
    A transaction list is private to the player who asked for it. The
    view carries the user it was opened for and takes no target, so
    there is no path through it that reads somebody else's payments.

    Components
    ----------
    The pagination controls, from `TransactionsPage`.
    """

    def __init__(
        self,
        icons:   IconRegistry,
        user:    discord.User | discord.Member,
        entries: Sequence[PaymentHistory],
        *,
        timeout: float = 180.0,
    ) -> None:
        super().__init__(timeout=timeout)

        self._icons   = icons
        self._user    = user
        self._entries = entries
        self._page    = 0

    # ── Rendering ─────────────────────────────────────────────────────────────

    def _current_page(self) -> TransactionsPage:
        """
        Resolve the page for the current page number.

        One page type, so the page number is the whole state.

        Returns
        -------
        `TransactionsPage`
            The page to render.
        """
        return TransactionsPage(
            self,
            self._icons,
            self._user,
            self._entries,
            self._page,
        )

    # ── Navigation ────────────────────────────────────────────────────────────

    async def set_page(
        self,
        interaction: discord.Interaction,
        page:        int,
    ) -> None:
        """
        Turn to a page and redraw.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The control press to answer.
        page : `int`
            Zero-based target page, already bounded by the control
            that asked for it.
        """
        self._page = page
        await self.show_page(interaction)
