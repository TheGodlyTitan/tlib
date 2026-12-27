from __future__ import annotations
from typing import TYPE_CHECKING

from endpoint.errors import ConfigurationError, PaginationError

if TYPE_CHECKING:
    from collections.abc import Hashable


__all__ = (
    "PAGE_CEILING",
    "PageGuard",
)


PAGE_CEILING = 1000
"""Pages a walk yields before refusing to continue."""


class PageGuard:
    """Refuses a walk that revisits a page or passes its ceiling.

    Raises
    ------
    `ConfigurationError`
        If the ceiling is below 1, as the first page is always yielded.
    """

    def __init__(self, limit: int) -> None:
        if limit < 1:
            raise ConfigurationError(
                f"a walk needs a limit of at least 1 page, not {limit}",
            )
        self.limit = limit
        self.pages = 1
        self.seen: set[Hashable] = set()

    def start(self, token: Hashable) -> None:
        """Record the token of the first page, which is always admitted."""
        self.seen.add(token)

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
        self.pages += 1
        if self.pages > self.limit:
            raise PaginationError(
                f"stopped after {self.limit} page(s): the API is still "
                f"supplying a next page",
            )
