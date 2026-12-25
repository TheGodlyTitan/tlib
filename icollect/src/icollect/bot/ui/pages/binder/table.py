from __future__ import annotations
from typing import TYPE_CHECKING

from bot.embeds import BinderTableEmbed
from ...buttons import (
    OptionsButton,
    ResetButton,
    BackButton,
)
from ...selects import (
    BinderScopeSelect,
    BinderCopySelect,
)
from ...types import BinderScope

from ..base import ListPage

from .options import BinderOptions
from .modal   import OptionsModal

if TYPE_CHECKING:
    import discord
    from typing import Sequence
    from bot.icons import IconRegistry
    from api.collection import (
        CollectionHoldings,
        CopyHolding,
    )
    from ...views.binder import BinderView


__all__ = (
    "BinderTablePage",
)


class BinderTablePage(ListPage["BinderView"]):
    """
    Every copy a player owns, as one table.

    This replaced four pages. A player used to pick a series, then an
    expansion, then a card, and the page at the end of that still named
    no copy they owned. Here the copies are one interaction from the
    front page and the hierarchy above them is one select beside the
    table.

    Fifteen rows
    ------------
    Discord caps an embed description at 4,096 characters and a custom
    emoji costs far more than the glyph it draws: `<:name:id>` with a
    19-digit snowflake and a 32-character name is 55 characters, and a
    row carries three of them. Fifteen rows clears the cap with
    headroom at that worst case, which
    `tests/bot/cogs/binder/test_table.py` pins rather than
    trusting.

    The figure moves with the icon count: fifteen at three icons,
    twelve while the expansion symbol made it four, and fifteen again
    now the symbol is off. One icon is three rows of the page, which is
    the trade any new cell has to clear.

    Sixteen also measures inside the cap, at about 40 characters to
    spare, and is not taken: a collector number longer than its column
    widens its row rather than being cut, and fifteen promo numbers
    like "SWSH284" are enough on their own to spend that. The page size
    has to hold for the worst page of real content, not the average
    one.

    A page size and not a config dial, for the reason
    `config/game/binder.yml` already records.

    Rows arrive, they are not computed
    ----------------------------------
    The view hands the filtered, ordered rows in rather than this page
    deriving them, because the copy page walks the same list with its
    previous and next controls. One owner of that list means the two
    screens cannot disagree about what "the next copy" is.

    Components
    ----------
    `BinderCopySelect`
    `BinderScopeSelect`
    `BackButton`, to the front page
    `OptionsButton`
    `ResetButton`
    """

    ROWS_PER_PAGE = 15

    SELECT_ROW = 0
    SCOPE_ROW  = 1
    BUTTON_ROW = 2

    def __init__(
        self,
        view:     BinderView,
        icons:    IconRegistry,
        holdings: CollectionHoldings,
        scope:    BinderScope,
        options:  BinderOptions,
        rows:     Sequence[CopyHolding],
        page:     int = 0,
    ) -> None:
        super().__init__(view, icons, page)
        self._holdings = holdings
        self._scope    = scope
        self._options  = options
        self._rows     = rows

    # ── Rows ──────────────────────────────────────────────────────────────────

    def get_rows(self) -> list[CopyHolding]:
        """
        Return every copy in scope, in the order the player chose.

        Returns
        -------
        `list[CopyHolding]`
            Every row, across all pages.
        """
        return list(self._rows)

    # ── Build ─────────────────────────────────────────────────────────────────

    def build_embed(self) -> discord.Embed:
        return BinderTableEmbed(
            icons    = self._icons,
            holdings = self._holdings,
            scope    = self._scope,
            options  = self._options,
            rows     = self.get_page_rows(),
        )

    def build_items(self) -> list[discord.ui.Item]:
        rows   = self.get_page_rows()
        update = self._view.update_options
        items: list[discord.ui.Item] = []

        if rows:
            items.append(
                BinderCopySelect(
                    icons    = self._icons,
                    rows     = rows,
                    on_click = self._view.go_copy,
                    row      = self.SELECT_ROW,
                ),
            )

        items.append(
            BinderScopeSelect(
                icons    = self._icons,
                rows     = self._scope_rows(),
                on_click = self._view.go_scope,
                holdings = self._holdings,
                current  = self._scope,
                row      = self.SCOPE_ROW,
            ),
        )

        items.append(
            BackButton(
                icons    = self._icons,
                on_click = self._view.go_menu,
                row      = self.BUTTON_ROW,
            ),
        )

        items.append(
            OptionsButton(
                icons = self._icons,
                row   = self.BUTTON_ROW,
                modal = OptionsModal(
                    icons           = self._icons,
                    rows            = self.get_rows(),
                    current_options = self._options,
                    on_submit       = update,
                ),
            ),
        )

        if not self._options.is_default:
            items.append(
                ResetButton(
                    icons    = self._icons,
                    on_click = update,
                    row      = self.BUTTON_ROW,
                ),
            )

        return items + self.build_pagination_items(self._view.set_page)

    # ── Scope ─────────────────────────────────────────────────────────────────

    def _scope_rows(self) -> list[BinderScope]:
        """
        Build the scopes the select offers from where the player is.

        One level at a time, because a select is one list and the
        content runs to seventeen series over sixty-three expansions.
        Showing every copy, it offers the series held; inside a series
        it offers the expansions held there, with the series itself
        still listed as the way back up one level.

        Series and expansions only
        --------------------------
        No option for the whole collection, which this select used to
        carry. A control that both narrows and widens has to be read
        before it can be used, and widening belongs on the front page:
        Back goes there, and its own select opens the collection whole.
        What is left here is one question, asked one level at a time.

        Only what the player holds appears, which is the one thing the
        old walk had right: a binder is not a checklist of the game.

        Returns
        -------
        `list[BinderScope]`
            The level below where the scope currently sits, and the
            series above it once one is set.
        """
        holdings = self._holdings
        series   = self._scope.series

        if series is None:
            return [
                BinderScope(series=row.series) for row in holdings.series
            ]

        return [
            BinderScope(series=series),
            *(
                BinderScope(series=series, expansion=row.expansion)
                for row in holdings.expansions(series.id)
            ),
        ]
