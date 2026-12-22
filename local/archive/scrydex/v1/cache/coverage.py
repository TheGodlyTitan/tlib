"""What the local dataset covers. docs/reference/cache.md "Coverage".

A local answer that cannot say whether it is the whole answer is a machine
for producing confidently incomplete results, which is the only reason this
module exists. Four states, one scope per row, and every figure in a
:class:`Coverage` either came off a page envelope the account paid for or
was counted from the rows it describes.

Nothing here is counted twice: ``pages_seen`` and ``records_held`` are
derived by :meth:`~scrydex.cache.CacheManager.coverage` from the records
and entity rows on disk rather than accumulated into a column, so a
coverage figure cannot drift from the data it is about.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

__all__ = ("COVERAGE_HORIZON", "Coverage", "CoverageState")

# How long a complete scope stays complete without being re-checked. The
# API offers no change feed, so a dataset that was whole a month ago is
# reported as stale rather than as current: one request at page_size=1
# re-reads total_count and settles it for a credit.
COVERAGE_HORIZON = 30 * 24 * 60 * 60.0


class CoverageState(StrEnum):
    """Whether a local answer is the whole answer, and why it might not be."""

    COMPLETE = "complete"
    PARTIAL = "partial"
    UNKNOWN = "unknown"
    STALE = "stale"


@dataclass(frozen=True, slots=True)
class Coverage:
    """One scope of one resource, in one language.

    ``scope`` is ``all`` for a resource's own collection and
    ``expansion:<id>`` for a sub-resource collection. ``records_held`` is
    counted from the entity rows and is therefore ``None`` for a scope with
    no projection to count, and for every scope but ``all`` — the entity
    table answers "how many cards are local", not "how many of them came
    from this page".
    """

    domain: str
    resource: str
    api_version: str
    language_code: str
    scope: str
    state: CoverageState
    total_count: int | None = None
    records_held: int | None = None
    pages_seen: int = 0
    pages_total: int | None = None
    first_seen: float | None = None
    last_checked: float | None = None

    @property
    def complete(self) -> bool:
        """Whether every record the API has for this scope is local."""
        return self.state is CoverageState.COMPLETE

    @property
    def fraction(self) -> float | None:
        """How much of the scope is local, or ``None`` where that is unknown.

        Unknown rather than zero: a scope with nothing counted and a scope
        that is genuinely empty are different answers, and reporting the
        first as 0.0 is the kind of confident wrongness this class exists
        to prevent.
        """
        if self.records_held is None or not self.total_count:
            return None
        return self.records_held / self.total_count
