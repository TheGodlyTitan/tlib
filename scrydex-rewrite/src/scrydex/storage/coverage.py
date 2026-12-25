from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass

if TYPE_CHECKING:
    from datetime import datetime
    from scrydex.account import Feature


__all__ = (
    "Coverage",
)


@dataclass(frozen=True, slots=True)
class Coverage:
    """How much of one collection the database holds.

    Attributes
    ----------
    expansion_id : `str`
        Empty for a collection spanning the game.
    record_count : `int`
        Records the API said the collection holds.
    held : `int` | `None`
        Rows held now. `None` if they cannot be counted.
    synced_at : `datetime`
        When the collection was last read whole.
    features : `frozenset[Feature]`
        What every record was up to date in, less what has since gone
        stale.
    language : `str` | `None`
        `None` for a collection of every language.
    """

    tcg:          str
    resource:     str
    expansion_id: str
    record_count: int
    held:         int | None
    synced_at:    datetime
    features:     frozenset[Feature]
    language:     str | None = None

    @property
    def complete(self) -> bool:
        """Whether every record the API has is held."""
        return self.held is not None and self.held >= self.record_count
