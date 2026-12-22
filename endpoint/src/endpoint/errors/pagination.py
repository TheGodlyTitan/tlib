from __future__ import annotations

from .base import EndpointError


__all__ = (
    "PaginationError",
)


class PaginationError(EndpointError):
    """A paginated traversal could not continue.

    Raised when a page is missing the cursor or link its strategy needs,
    or when a traversal revisits a cursor it has already seen.
    """
