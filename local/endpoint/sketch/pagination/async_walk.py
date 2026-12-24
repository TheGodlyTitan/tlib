"""
Sketch improvements to endpoint.pagination.async_walk.py

- Single import per line
- Page and Token are sufficiently descriptive, and their declaration clearly identifies them as type parameters.
- AsyncGenerator > AsyncIterator: This is more precise because the function is an asynchronous generator.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from endpoint.pagination.guard import (
    PAGE_CEILING,
    PageGuard,
)

if TYPE_CHECKING:
    from collections.abc import (
        AsyncGenerator, 
        Awaitable, 
        Callable, 
        Hashable,
    )


__all__ = (
    "paginate_async",
)


async def paginate_async[Page, Token: Hashable](
    first: Page,
    token: Callable[[Page], Token | None],
    fetch: Callable[[Token], Awaitable[Page]],
    limit: int = PAGE_CEILING,
) -> AsyncGenerator[Page, None]:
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
