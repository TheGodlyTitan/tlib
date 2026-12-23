from __future__ import annotations

from .base import EndpointError


__all__ = (
    "PaginationError",
)


class PaginationError(EndpointError):
    """A paginated traversal could not continue.

    Raised when what follows a page cannot be read, when a page names one
    already visited, or when a traversal passes its page limit.
    """
