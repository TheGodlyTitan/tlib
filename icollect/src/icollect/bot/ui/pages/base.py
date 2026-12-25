from __future__ import annotations
from typing import TYPE_CHECKING

from discord import ButtonStyle

from ..buttons import (
    PreviousPageButton,
    NextPageButton,
    ModalButton
)
from ..modals import JumpPageModal

if TYPE_CHECKING:
    import discord
    from discord import (
        Embed,
        ui,
    )
    from bot.icons import IconRegistry
    from ..types import ItemCallback


__all__ = (
    "ListPage",
    "Page",
)


class Page:
    """
    Builds the embed and components for one page state.
    Constructed fresh on every render from the view's current
    state. Holds no state of its own beyond what it needs
    to build itself, and does no navigation.
    """

    def build_embed(self) -> Embed:
        raise NotImplementedError

    def build_items(self) -> list[ui.Item]:
        raise NotImplementedError


class ListPage[View](Page):
    """
    Base for a page that lists rows across several pages.

    Holds the two things every listing page shares: slicing the full row
    set down to the current page, and building the pagination controls.
    A subclass supplies `get_rows` and gets the rest.

    Generic over its view, so a subclass states which view it navigates
    through and `self._view` is typed as that rather than as the base of
    every view in the project.

    Rows in, rows out
    -----------------
    `get_rows` returns the *whole* filtered, ordered row set, not a page
    of it. That is what lets the total, the page count and the range
    label all be derived here rather than passed in. For a page whose
    rows come from the catalog it costs nothing, since the rows are a
    tuple the catalog already holds. A page whose rows come from a
    paged query overrides this, because such a query cannot know its own
    total.

    Layout
    ------
    Discord allows five component rows, 0-4. Pagination goes on the last
    by default; a page that needs the space says so with
    `PAGINATION_ROW`.
    """

    ROWS_PER_PAGE  = 25
    PAGINATION_ROW = 4

    def __init__(
        self,
        view:  View,
        icons: IconRegistry,
        page:  int = 0,
    ) -> None:
        self._view  = view
        self._icons = icons
        self._page  = page

    # ── Rows ──────────────────────────────────────────────────────────────────

    def get_rows(self) -> list:
        """
        Return the full filtered, ordered row set for this page.

        Returns
        -------
        `list`
            Every row, across all pages.
        """
        raise NotImplementedError

    def get_page_rows(self) -> list:
        """
        Return just the rows falling on the current page.

        Returns
        -------
        `list`
            At most `ROWS_PER_PAGE` rows.
        """
        rows  = self.get_rows()
        start = self._page * self.ROWS_PER_PAGE
        return rows[start : start + self.ROWS_PER_PAGE]

    @property
    def total_rows(self) -> int:
        """How many rows there are in total, across every page."""
        return len(self.get_rows())

    # ── Pagination ────────────────────────────────────────────────────────────

    @property
    def total_pages(self) -> int:
        """
        How many pages the rows fill.

        At least one: an empty result still renders a page, saying so.
        """
        return max(1, -(-self.total_rows // self.ROWS_PER_PAGE))

    @property
    def needs_pagination(self) -> bool:
        """Whether there are more rows than fit on one page."""
        return self.total_rows > self.ROWS_PER_PAGE

    def page_range(self, page: int) -> str:
        """
        Render which rows a page covers, as a label.

        Parameters
        ----------
        page : `int`
            Zero-based page index.

        Returns
        -------
        `str`
            e.g. ``"(26-50)"``.
        """
        start = page * self.ROWS_PER_PAGE + 1
        end   = min((page + 1) * self.ROWS_PER_PAGE, self.total_rows)
        return f"({start}-{end})"

    def build_pagination_items(
        self,
        on_page: ItemCallback[int],
    ) -> list[discord.ui.Item]:
        """
        Build the previous / jump / next controls.

        Takes the handler rather than declaring an abstract method for
        it. Seven subclasses implemented that method as one line
        forwarding to the view, which is what the controls take
        anyway: a page hands over the view method it means.

        Parameters
        ----------
        on_page : `ItemCallback[int]`
            Called with the interaction and the zero-based page asked
            for, by all three controls.

        Returns
        -------
        `list[discord.ui.Item]`
            The three controls, or nothing at all when everything fits
            on one page. A disabled pair of arrows around "Page 1/1" is
            three components of pure noise.
        """
        if not self.needs_pagination:
            return []

        modal = JumpPageModal(
            current_page = self._page,
            total_pages  = self.total_pages,
            page_range   = self.page_range,
            on_submit    = on_page,
        )

        return [
            PreviousPageButton(
                icons    = self._icons,
                page     = self._page,
                on_click = on_page,
                row      = self.PAGINATION_ROW,
            ),
            ModalButton(
                modal = modal,
                label = f"Page {self._page + 1}/{self.total_pages}",
                style = ButtonStyle.primary,
                emoji = self._icons.get_ui("book_open_text"),
                row   = self.PAGINATION_ROW,
            ),
            NextPageButton(
                icons       = self._icons,
                page        = self._page,
                total_pages = self.total_pages,
                on_click    = on_page,
                row         = self.PAGINATION_ROW,
            ),
        ]
