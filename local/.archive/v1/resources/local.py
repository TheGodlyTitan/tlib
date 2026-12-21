"""Filtering what is already on disk, and saying how much that is.

docs/reference/cache.md's second job for the cache — serve data locally to
callers who want the dataset more than the API — needs two things the first
job never did: an index to filter on, and a statement of what the local
dataset covers. The entity rows are the first. This is the second.

The rule the shape enforces: **a local answer carries its own coverage.**
:class:`LocalResult` holds the rows and the :class:`~scrydex.cache.Coverage`
together and there is no method anywhere that hands back local rows without
it, because filtering 16,941 of a catalogue's 25,782 cards and returning
1,435 of them as though they were the answer is the worst kind of defect —
a wrong result that looks exactly like a right one.

A local filter also never stands in for an API query. It answers from what
is local and says so; it does not fall back to a request, and nothing here
spends a credit.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..cache.coverage import Coverage

__all__ = ("LOCAL_PAGE_SIZE", "LocalResult")

# The API's own page size, reused so a caller pages the local dataset the
# way they page a collection. Nothing is paid for here, so the ceiling is
# memory rather than credits and there is no maximum to enforce.
LOCAL_PAGE_SIZE = 100


@dataclass(frozen=True, slots=True)
class LocalResult[T]:
    """One page of local records, and what the local dataset covers.

    Deliberately not a sequence: a caller reaches the rows through
    ``.data``, and whatever they do with them, ``.coverage`` came back in
    the same object and says whether the rows are the whole answer.

    ``count`` is this page and ``total_count`` is everything the filter
    matched locally — the same pair, with the same meanings,
    :class:`~scrydex.models.PaginatedResponse` uses for a page from the
    API. What ``coverage.total_count`` holds is the different and larger
    number: what the API says exists.
    """

    data: list[T]
    coverage: Coverage
    page: int
    page_size: int
    count: int
    total_count: int

    @property
    def total_pages(self) -> int:
        """How many local pages this filter has, at this page size."""
        if self.page_size <= 0:
            return 0
        return (self.total_count + self.page_size - 1) // self.page_size
