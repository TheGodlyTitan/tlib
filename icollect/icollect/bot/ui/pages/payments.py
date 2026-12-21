from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    ClassVar,
)

from bot.embeds import TransactionsEmbed

from .base import ListPage

if TYPE_CHECKING:
    from typing import Sequence
    import discord
    from database.models import PaymentHistory
    from bot.icons import IconRegistry
    from ..views.payments import TransactionsView


__all__ = (
    "TransactionsPage",
)


class TransactionsPage(ListPage["TransactionsView"]):
    """
    One page of a player's transaction history.

    Rows are the entries the service already read, so `get_rows`
    returns them as they stand: the query ran once when the command
    was invoked and a page turn slices what is in memory. `ListPage`
    does the slicing and builds the controls.

    Ten rows to a page rather than the inherited twenty-five. A row
    carries a mention and a timestamp Discord renders at its own
    width, and twenty-five of those is a wall.

    Components
    ----------
    The pagination controls, and nothing else. There is nothing on a
    transaction to open.
    """

    ROWS_PER_PAGE: ClassVar[int] = 10

    def __init__(
        self,
        view:    TransactionsView,
        icons:   IconRegistry,
        user:    discord.User | discord.Member,
        entries: Sequence[PaymentHistory],
        page:    int = 0,
    ) -> None:
        super().__init__(view, icons, page)
        self._user    = user
        self._entries = entries

    # ── Rows ──────────────────────────────────────────────────────────────────

    def get_rows(self) -> list[PaymentHistory]:
        """
        Return every transaction read for this player.

        Returns
        -------
        `list[PaymentHistory]`
            Every entry, across all pages, newest first.
        """
        return list(self._entries)

    # ── Build ─────────────────────────────────────────────────────────────────

    def build_embed(self) -> discord.Embed:
        return TransactionsEmbed(
            icons   = self._icons,
            user    = self._user,
            entries = self._entries,
            rows    = self.get_page_rows(),
        )

    def build_items(self) -> list[discord.ui.Item]:
        return self.build_pagination_items(self._view.set_page)
