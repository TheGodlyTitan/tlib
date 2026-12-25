from __future__ import annotations
from typing import TYPE_CHECKING

from bot.embeds import BinderMenuEmbed
from ...buttons import ExitButton
from ...selects import BinderScopeSelect
from ...types import BinderScope

from ..base import ListPage

if TYPE_CHECKING:
    import discord
    from bot.icons import IconRegistry
    from lib.enums import SeriesCategory
    from api.collection import (
        CollectionHoldings,
        SeriesHolding,
    )
    from ...views.binder import BinderView


__all__ = (
    "BinderMenuPage",
)


class BinderMenuPage(ListPage["BinderView"]):
    """
    The binder's front page: the collection's totals, series by series.

    Where `/binder` opens, and the one screen that describes the
    collection rather than listing it. The table was the front page for
    one revision, which answered "what do I own" and nothing above it:
    a player with three thousand copies arrived at twelve of them with
    no sense of the shape of the whole.

    What it also buys is somewhere to put what comes next. Collection
    completion, showcases and copy actions each want a front page to
    hang off, and a table of copies is the wrong place for any of them.

    A page is a category
    --------------------
    Official TCG, then Pocket, then Custom Cards — every series of one
    category on one page, however many that is, rather than a fixed
    count of rows spilling a category across two pages. A collector
    thinks in categories and not in eights, and the page turn then
    means something: it moves between kinds of content rather than
    through an arbitrary cut of the same list.

    This is why the four `ListPage` members below are overridden. The
    base slices `get_rows` by `ROWS_PER_PAGE`, which cannot express a
    page whose length is whatever the category holds.

    The description has the room. A series row is about 115 characters
    against the table row's 220, because the bar is drawn in text, so
    the seventeen series of Official TCG come to under half of
    Discord's 4,096-character cap.

    One select, two levels
    ----------------------
    The select offers one option per series on this page, and opens
    the table on it. It is the same `BinderScopeSelect` the table
    carries, with different rows: a scope is a scope whether it is
    picked here or there, so there is one component and one callback
    rather than two of each.

    Components
    ----------
    `BinderScopeSelect`
    `ExitButton`
    """

    SELECT_ROW = 0
    BUTTON_ROW = 1

    def __init__(
        self,
        view:     BinderView,
        icons:    IconRegistry,
        holdings: CollectionHoldings,
        page:     int = 0,
    ) -> None:
        super().__init__(view, icons, page)
        self._holdings = holdings

    # ── Rows ──────────────────────────────────────────────────────────────────

    def get_rows(self) -> list[SeriesHolding]:
        """
        Return every series the player holds a card in, oldest first.

        Only what they hold. A binder is not a checklist of the game,
        so a series with nothing in it is absent rather than listed at
        zero — which is also what keeps the select from offering a
        scope that would open an empty table.

        Returns
        -------
        `list[SeriesHolding]`
            Every series, across all pages.
        """
        return list(self._holdings.series)

    # ── Pages ─────────────────────────────────────────────────────────────────

    def _categories(self) -> list[tuple[SeriesCategory, list[SeriesHolding]]]:
        """
        Group the held series into the pages they are drawn on.

        One entry per category the player holds something in, in the
        order the holdings arrive, which is catalog order — so Official
        TCG leads, being the oldest content. A category held nothing in
        is absent rather than an empty page, for the reason `get_rows`
        gives about series.

        Returns
        -------
        `list[tuple[SeriesCategory, list[SeriesHolding]]]`
            Each category paired with its series, oldest first.
        """
        pages: dict[SeriesCategory, list[SeriesHolding]] = {}

        for row in self.get_rows():
            pages.setdefault(row.series.category.type, []).append(row)

        return list(pages.items())

    def _current(self) -> tuple[SeriesCategory, list[SeriesHolding]] | None:
        """
        The category on screen, or None when the player holds nothing.

        Clamped, because `_page` outlives the list it indexes: the view
        carries one page field across both listings, and holdings
        reloaded by Refresh can come back a category shorter.
        """
        pages = self._categories()

        if not pages:
            return None
        return pages[min(self._page, len(pages) - 1)]

    def get_page_rows(self) -> list[SeriesHolding]:
        current = self._current()
        return current[1] if current is not None else []

    @property
    def total_pages(self) -> int:
        return max(1, len(self._categories()))

    @property
    def needs_pagination(self) -> bool:
        return len(self._categories()) > 1

    def page_range(self, page: int) -> str:
        """Name the category a page covers, where the base counts rows."""
        return f"({self._categories()[page][0].label})"

    # ── Build ─────────────────────────────────────────────────────────────────

    def build_embed(self) -> discord.Embed:
        current = self._current()

        return BinderMenuEmbed(
            icons    = self._icons,
            holdings = self._holdings,
            rows     = current[1] if current is not None else [],
            category = current[0] if current is not None else None,
        )

    def build_items(self) -> list[discord.ui.Item]:
        rows  = self.get_page_rows()
        items: list[discord.ui.Item] = []

        if rows:
            items.append(
                BinderScopeSelect(
                    icons       = self._icons,
                    rows        = self._scope_rows(rows),
                    on_click    = self._view.go_scope,
                    holdings    = self._holdings,
                    current     = BinderScope(),
                    placeholder = "Open a series...",
                    row         = self.SELECT_ROW,
                ),
            )

        items.append(
            ExitButton(
                icons = self._icons,
                row   = self.BUTTON_ROW,
            ),
        )

        return items + self.build_pagination_items(self._view.set_page)

    # ── Scope ─────────────────────────────────────────────────────────────────

    @staticmethod
    def _scope_rows(
        rows: list[SeriesHolding],
    ) -> list[BinderScope]:
        """
        Build the scopes the select offers: one per series on this page.

        The series on the page rather than every series held, so the
        select and the rows beside it always agree about what is on
        screen.

        The whole collection is not among them. It led the list for one
        revision and opened a table spanning every category at once,
        which is the view this page exists to replace — a player
        arriving at three thousand copies in no stated order.

        Parameters
        ----------
        rows : `list[SeriesHolding]`
            The series on the current page.

        Returns
        -------
        `list[BinderScope]`
            One scope per series.
        """
        # ponytail: a category of more than 25 series loses its tail to
        # `MAX_SELECT_OPTIONS`, since the page no longer caps its rows.
        # Official TCG runs to seventeen; split the select by era if a
        # category ever clears twenty-five.
        return [BinderScope(series=row.series) for row in rows]
