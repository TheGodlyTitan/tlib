from __future__ import annotations
from typing import TYPE_CHECKING

from .guard import (
    PAGE_CEILING,
    PageGuard,
)

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable, Hashable


__all__ = (
    "paginate_async",
)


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
        if following is None or following == "":
            return
        guard.admit(following)
        page = await fetch(following)
