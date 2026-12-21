from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass, field

if TYPE_CHECKING:
    from enum import Enum


__all__ = (
    "IconCoverage",
)


@dataclass(frozen=True, slots=True)
class IconCoverage:
    """
    What one `IconRegistry.load()` pass found for every registered enum
    domain.

    Attributes
    ----------
    placeholders : `dict[type[Enum], tuple[Enum, ...]]`
        Case A, per domain: a member whose entry is an explicit `null`,
        or whose id does not resolve to a fetched application emoji. The
        author knows the icon is not ready. Not an error.
    missing : `dict[type[Enum], tuple[Enum, ...]]`
        Case B, per domain: a member an `"exhaustive"` registration
        expects, with no entry for it at all. Nobody accounted for this
        member.
    """

    placeholders: dict[type[Enum], tuple[Enum, ...]] = field(default_factory=dict)
    missing:      dict[type[Enum], tuple[Enum, ...]] = field(default_factory=dict)

    @property
    def placeholder_count(self) -> int:
        """Total Case A entries across every domain."""
        return sum(len(v) for v in self.placeholders.values())

    @property
    def missing_count(self) -> int:
        """Total Case B entries across every domain."""
        return sum(len(v) for v in self.missing.values())
