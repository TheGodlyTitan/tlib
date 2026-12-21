"""Walks a Congress.gov collection across its pages.

The API hands back the next page as a complete URL in
``pagination.next``, query string and every filter included. Following
that link beats rebuilding the request with a bumped offset: the link
already carries whatever the original call filtered on, so nothing can
drift between pages.

Endpoint supplies the two pieces this needs -- `AsyncClient.follow` sends
a URL an API supplied, and does not attach credentials to one that points
off the client's own origin -- and leaves the strategy here, because
every API paginates differently. ``ISSUES.md`` issue 10 records why that
boundary sits where it does.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from endpoint import PaginationError

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from typing import Any

    from .client import AsyncCongress
    from .models import Page


__all__ = (
    "PAGE_CEILING",
    "walk_pages",
    "collect",
)


PAGE_CEILING = 1000
"""Pages `walk_pages` will follow before refusing to continue.

A guard against a server that keeps answering with a next link, which
would otherwise spend the hourly allowance in one loop.
"""


async def walk_pages[PageT: Page[Any]](
    client: AsyncCongress,
    first:  PageT,
    model:  type[PageT],
    limit:  int = PAGE_CEILING,
) -> AsyncIterator[PageT]:
    """Yield each page of a collection, starting from one already fetched.

    The first page is yielded as given, then each ``pagination.next``
    link is followed until the API stops supplying one.

    Parameters
    ----------
    first
        A page already retrieved, which is what names the collection and
        carries the filters every later page inherits.
    model
        The page model to decode each following page into. The same type
        as `first`, which cannot be read off the value at runtime.
    limit
        Pages to yield at most, `PAGE_CEILING` by default.

    Yields
    ------
    `PageT`
        Each page in order, `first` included.

    Raises
    ------
    `PaginationError`
        If the API supplies more than `limit` pages, which means a
        traversal that would not terminate on its own.

    Examples
    --------
    .. code-block:: python

        first = await congress.bills.search(limit=250)
        async for page in walk_pages(congress, first, BillPage):
            for bill in page.items:
                print(bill.citation)
    """
    page = first
    seen = 0

    while True:
        yield page
        seen += 1

        following = page.pagination.next
        if following is None:
            return

        if seen >= limit:
            raise PaginationError(
                f"stopped after {seen} page(s): the API is still supplying "
                f"a next link, which would spend the hourly allowance",
            )

        page = await client.follow(following, model)


async def collect[ItemT](
    client: AsyncCongress,
    first:  Page[ItemT],
    model:  type[Page[ItemT]],
    limit:  int = PAGE_CEILING,
) -> list[ItemT]:
    """Return every item across a collection's pages, in order.

    Convenience over `walk_pages` for a collection small enough to hold
    in memory. A full bill sweep is not: prefer iterating pages.

    Parameters
    ----------
    limit
        Pages to read at most, which bounds both the memory and the
        requests this costs.
    """
    items: list[ItemT] = []
    async for page in walk_pages(client, first, model, limit):
        items.extend(page.items)
    return items
