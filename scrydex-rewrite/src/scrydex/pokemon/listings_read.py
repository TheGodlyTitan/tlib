from __future__ import annotations
from typing import TYPE_CHECKING, Any
from dataclasses import dataclass, field

if TYPE_CHECKING:
    from scrydex.api import ScrydexResponse


__all__ = (
    "ListingsRead",
)


@dataclass(frozen=True, slots=True)
class ListingsRead:
    """The listings of one card, as far as its pages were read.

    Attributes
    ----------
    wanted : `int`
        How many listings to read.
    complete : `bool`
        Whether there are enough, or no more.
    """

    wanted:   int
    complete: bool = False
    _count:   int  = 0
    _held:    dict[object, dict[str, Any]] = field(default_factory=dict)

    @property
    def listings(self) -> list[dict[str, Any]]:
        """The listings wanted, in order."""
        return list(self._held.values())[:self.wanted]

    def add(self, page: ScrydexResponse) -> ListingsRead:
        """Return what was read with one more page.

        A record that is no object is left out. A sale added between two
        pages puts one listing on both, and it is kept once.
        """
        held = dict(self._held)
        for record in page.data:
            if isinstance(record, dict):
                id = record.get("id")
                held.setdefault(
                    id if isinstance(id, str) else object(),
                    page.stamp(record),
                )
        count = self._count + len(page.data)
        done  = (
            not page.data
            or len(held) >= self.wanted
            or count >= (page.total_count or 0)
        )
        return ListingsRead(self.wanted, done, count, held)
