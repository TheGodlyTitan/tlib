from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    ClassVar,
)

from bot.embeds import GradingHistoryEmbed

from ...buttons import BackButton

from ..base import ListPage

if TYPE_CHECKING:
    from typing import Sequence
    import discord
    from bot.icons import IconRegistry
    from api.grading import GradingClaim
    from ...views.grading import GradingView


__all__ = (
    "GradingHistoryPage",
)


class GradingHistoryPage(ListPage["GradingView"]):
    """
    One page of the cards a player has had graded.

    Rows are the claims the view already read, so `get_rows` returns
    them as they stand: the query ran once when the History button was
    first pressed, and a page turn slices what is in memory.
    `ListPage` does the slicing, counts the pages and builds the
    controls.

    Fourteen rows to a page rather than the inherited twenty-five,
    laid out as one table by `GradingHistoryEmbed`. A row costs four
    emoji and a timestamp before the card's name, which at the longest
    art in the registry is 271 characters of a 4,096-character
    description. The embed's docstring carries the rest of the
    arithmetic.

    An empty history still renders. `total_pages` is at least one by
    construction, so a player who has graded nothing reads a page
    saying so rather than finding the button gone.

    Components
    ----------
    `BackButton`, which returns to the board
    The pagination controls, when the claims do not fit on one page
    """

    ROWS_PER_PAGE: ClassVar[int] = 14

    BUTTON_ROW: ClassVar[int] = 0

    def __init__(
        self,
        view:   GradingView,
        icons:  IconRegistry,
        claims: Sequence[GradingClaim],
        page:   int = 0,
    ) -> None:
        super().__init__(view, icons, page)
        self._claims = claims

    # ── Rows ──────────────────────────────────────────────────────────────────

    def get_rows(self) -> list[GradingClaim]:
        """
        Return every claim read for this player.

        Returns
        -------
        `list[GradingClaim]`
            Every claim, across all pages, newest first.
        """
        return list(self._claims)

    # ── Build ─────────────────────────────────────────────────────────────────

    def build_embed(self) -> discord.Embed:
        return GradingHistoryEmbed(
            icons  = self._icons,
            claims = self._claims,
            rows   = self.get_page_rows(),
        )

    def build_items(self) -> list[discord.ui.Item]:
        view = self._view

        return [
            BackButton(
                icons    = self._icons,
                on_click = view.go_home,
                row      = self.BUTTON_ROW,
            ),
            *self.build_pagination_items(view.set_page),
        ]
