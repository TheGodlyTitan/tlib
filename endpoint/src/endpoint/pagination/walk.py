from __future__ import annotations
from typing import TYPE_CHECKING

from .guard import (
    PAGE_CEILING,
    PageGuard,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Hashable, Iterator


__all__ = (
    "paginate",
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
        Returns what names the page after the one given. `None` or an
        empty string ends the walk.
    fetch
        Returns the page one token names.
    limit
        Pages to yield at most, 1 or more.

    Raises
    ------
    `ConfigurationError`
        If `limit` is below 1, when the first page is asked for.
    `PaginationError`
        If a page names one already visited, or more than `limit` exist.
        The token of `first` is not known, so a page that names `first`
        is followed like any other, and `first` can be yielded twice.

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
        if following is None or following == "":
            return
        guard.admit(following)
        page = fetch(following)
