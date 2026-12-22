"""The collection envelope, confirmed against the API on 2026-11-11.

See docs/reference/api-endpoints.md "Pagination". Walking the pages is
stage 8's; this is the shape one page arrives in.
"""

from __future__ import annotations

from .base import ScrydexModel

__all__ = ("PaginatedResponse",)


class PaginatedResponse[T](ScrydexModel):
    """``page``, ``page_size``, ``count``, ``total_count`` and ``data``.

    No ``status`` field and no camel-case aliases: the recorded response
    carries neither, and the API names every one of these as Python would.
    """

    data: list[T]
    page: int
    page_size: int
    count: int
    total_count: int

    @property
    def total_pages(self) -> int:
        """How many requests the whole collection costs, at this page size."""
        if self.page_size <= 0:
            return 0
        return (self.total_count + self.page_size - 1) // self.page_size
