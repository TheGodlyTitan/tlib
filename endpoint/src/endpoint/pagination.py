"""Holds the page walk every pagination scheme shares.

Schemes differ in what names the next page: an offset, a cursor, a URL
in the body, a ``Link`` header. They agree on the loop around it, and on
needing a guard against a server that never stops. An SDK supplies the
two parts that differ as functions.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from .errors import PaginationError

if TYPE_CHECKING:
    from collections.abc import (
        AsyncIterator,
        Awaitable,
        Callable,
        Hashable,
        Iterator,
    )


__all__ = (
    "paginate_async",
    "PAGE_CEILING",
    "PageGuard",
    "paginate",
)


PAGE_CEILING = 1000
"""Pages a walk yields before refusing to continue."""


class PageGuard:
    """Refuses a walk that revisits a page or passes its ceiling."""

    def __init__(self, limit: int) -> None:
        self.limit = limit
        self.seen: set[Hashable] = set()

    def admit(self, token: Hashable) -> None:
        """Record one page token.

        Raises
        ------
        `PaginationError`
            If the token was already followed, or the ceiling is reached.
        """
        if token in self.seen:
            raise PaginationError(
                "stopped: the API supplied a next page already visited",
            )
        self.seen.add(token)
        if len(self.seen) >= self.limit:
            raise PaginationError(
                f"stopped after {self.limit} page(s): the API is still "
                f"supplying a next page",
            )


def paginate[PageT, TokenT: Hashable](
    first: PageT,
    token: Callable[[PageT], TokenT | None],
    fetch: Callable[[TokenT], PageT],
    limit: int = PAGE_CEILING,
) -> Iterator[PageT]:
    """Yield `first` and every page after it.

    Parameters
    ----------
    token
        Returns what names the page after the one given, or `None` on
        the last.
    fetch
        Returns the page one token names.
    limit
        Pages to yield at most.

    Raises
    ------
    `PaginationError`
        If a page names one already visited, or more than `limit` exist.

    Examples
    --------
    .. code-block:: python

        pages = paginate(
            first = api.customers.list(),
            token = lambda page: page.data[-1].id if page.has_more else None,
            fetch = lambda last: api.customers.list(starting_after=last),
        )
    """
    guard = PageGuard(limit)
    page  = first
    while True:
        yield page
        following = token(page)
        if following is None:
            return
        guard.admit(following)
        page = fetch(following)


async def paginate_async[PageT, TokenT: Hashable](
    first: PageT,
    token: Callable[[PageT], TokenT | None],
    fetch: Callable[[TokenT], Awaitable[PageT]],
    limit: int = PAGE_CEILING,
) -> AsyncIterator[PageT]:
    """Yield `first` and every page after it, awaiting `fetch`.

    Takes the same arguments as `paginate` and raises the same errors.
    """
    guard = PageGuard(limit)
    page  = first
    while True:
        yield page
        following = token(page)
        if following is None:
            return
        guard.admit(following)
        page = await fetch(following)
