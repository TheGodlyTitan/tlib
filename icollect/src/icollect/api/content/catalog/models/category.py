from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass, field

from .collection import CardCollection
from .stats import CardStats, PrintStats

if TYPE_CHECKING:
    from lib.enums import (
        SeriesCategory,
        SeriesEra,
        ExpansionType,
    )
    from lib.types import SeriesID
    from .card import Card
    from .print import Print
    from .set import Set
    from .expansion import Expansion
    from .series import Series


__all__ = (
    "Category",
)


@dataclass(frozen=True, slots=True, eq=False)
class Category(CardCollection):
    """
    A derived grouping of series sharing a `SeriesCategory`.

    The only level with no backing table — categories exist because
    series declare one, so this is assembled at build time by grouping.
    That makes it the natural root of the object graph: every other
    cached object can reach its category by walking up.

    Attributes
    ----------
    type : `SeriesCategory`
        The category this groups. Named `type` rather than `category` so
        `set.category.type` reads as a kind, and so the attribute does
        not collide with the `category` back-reference every descendant
        exposes.
    series : `tuple[Series, ...]`
        Every series in this category, oldest first. Wired during build.
    expansions, sets, cards, prints
        Everything below, pre-flattened. Wired during build.
    """

    # ── Identity ──────────────────────────────────────────────────────────────

    type: SeriesCategory

    # ── Graph ─────────────────────────────────────────────────────────────────
    #
    # Wired by the builder's linking pass; see `catalog/builder.py`.

    series:     tuple[Series, ...]    = field(default=(), repr=False)
    expansions: tuple[Expansion, ...] = field(default=(), repr=False)
    sets:       tuple[Set, ...]       = field(default=(), repr=False)
    cards:      tuple[Card, ...]      = field(default=(), repr=False)
    prints:     tuple[Print, ...]     = field(default=(), repr=False)

    card_stats:  CardStats  = field(default_factory=CardStats,  repr=False)
    print_stats: PrintStats = field(default_factory=PrintStats, repr=False)

    # ── Display ───────────────────────────────────────────────────────────────

    @property
    def label(self) -> str:
        """Human-readable display label."""
        return self.type.label

    @property
    def value(self) -> str:
        """The underlying slug stored in the database."""
        return self.type.value

    # ── Series ────────────────────────────────────────────────────────────────

    @property
    def series_count(self) -> int:
        """Number of series in this category."""
        return len(self.series)

    @property
    def expansion_count(self) -> int:
        """Number of expansions across every series."""
        return len(self.expansions)

    @property
    def set_count(self) -> int:
        """Number of sets across every series."""
        return len(self.sets)

    def series_by_id(self, series_id: SeriesID, /) -> Series | None:
        """
        Return one of this category's series by ID.

        Parameters
        ----------
        series_id : `SeriesID`
            The series to look up.

        Returns
        -------
        `Series` | `None`
            The matching series, or None if it is not in this category.
        """
        return next((s for s in self.series if s.id == series_id), None)

    def series_by_era(self, era: SeriesEra, /) -> tuple[Series, ...]:
        """
        Return every series of the given era.

        Parameters
        ----------
        era : `SeriesEra`
            The era to match.

        Returns
        -------
        `tuple[Series, ...]`
            Matching series, oldest first.
        """
        return tuple(s for s in self.series if s.era is era)

    def expansions_by_type(
        self,
        type: ExpansionType,
        /,
    ) -> tuple[Expansion, ...]:
        """
        Return every expansion of the given type in this category.

        Parameters
        ----------
        type : `ExpansionType`
            The type to match.

        Returns
        -------
        `tuple[Expansion, ...]`
            Matching expansions, oldest first.
        """
        return tuple(e for e in self.expansions if e.type is type)

    # ── Chronology ────────────────────────────────────────────────────────────

    @property
    def eras_present(self) -> frozenset[SeriesEra]:
        """Every era actually present among this category's series."""
        return frozenset(s.era for s in self.series)
