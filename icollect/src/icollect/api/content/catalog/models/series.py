from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass, field

from .collection import CardCollection
from .stats import CardStats, PrintStats

if TYPE_CHECKING:
    from datetime import date
    from lib.enums import (
        SeriesCategory,
        SeriesEra,
        ExpansionType,
    )
    from lib.types import SeriesID, ExpansionID
    from .card import Card
    from .print import Print
    from .set import Set
    from .expansion import Expansion
    from .category import Category


__all__ = (
    "Series",
)


@dataclass(frozen=True, slots=True, eq=False)
class Series(CardCollection):
    """
    A read-only snapshot of a SeriesRow, wired into the catalog graph.

    The top-level grouping of content. Everything below it —
    expansions, sets, cards, prints — is pre-flattened onto this object,
    so "how many rare cards are in Scarlet & Violet" is a stat lookup
    rather than a three-level walk.

    Attributes
    ----------
    id : `SeriesID`
        Unique identifier.
    name : `str`
        Display name.
    era : `SeriesEra`
        Vintage, classic or modern.
    release_date : `date`
        First release date.
    weight : `float`
        Draw weight relative to other series.
    image_url : `str` | `None`
        Series logo or artwork.
    category : `Category`
        The owning category. Wired during build.
    expansions : `tuple[Expansion, ...]`
        Every expansion in this series, oldest first. Wired during build.
    sets, cards, prints
        Everything below, pre-flattened. Wired during build.
    """

    # ── Identity ──────────────────────────────────────────────────────────────

    id:   SeriesID
    name: str
    era:  SeriesEra

    # ── Metadata ──────────────────────────────────────────────────────────────

    release_date: date
    weight:       float
    image_url:    str | None

    # ── Graph ─────────────────────────────────────────────────────────────────
    #
    # Wired by the builder's linking pass; see `catalog/builder.py`.

    category: Category = field(default=None, repr=False)  # type: ignore[assignment]

    expansions: tuple[Expansion, ...] = field(default=(), repr=False)
    sets:       tuple[Set, ...]       = field(default=(), repr=False)
    cards:      tuple[Card, ...]      = field(default=(), repr=False)
    prints:     tuple[Print, ...]     = field(default=(), repr=False)

    card_stats:  CardStats  = field(default_factory=CardStats,  repr=False)
    print_stats: PrintStats = field(default_factory=PrintStats, repr=False)

    # ── Ancestors ─────────────────────────────────────────────────────────────

    @property
    def category_type(self) -> SeriesCategory:
        """
        The owning category's `SeriesCategory`.

        Read off the parent object rather than parsed out of `id`. v1's
        `SeriesID.category` derived it from the ID prefix, which its own
        docstring flagged as fragile.
        """
        return self.category.type

    # ── Expansions ────────────────────────────────────────────────────────────

    @property
    def expansion_count(self) -> int:
        """Number of expansions in this series."""
        return len(self.expansions)

    @property
    def set_count(self) -> int:
        """Number of sets across every expansion."""
        return len(self.sets)

    @property
    def expansion_types_present(self) -> frozenset[ExpansionType]:
        """Every expansion type actually present in this series."""
        return frozenset(e.type for e in self.expansions)

    def expansions_by_type(
        self,
        type: ExpansionType,
        /,
    ) -> tuple[Expansion, ...]:
        """
        Return every expansion of the given type.

        Replaces v1's five near-identical properties
        (`regular_expansion_list`, `special_expansion_list`, … ) plus
        their five paired counts — one parameterised method instead of
        ten members that each did the same filter.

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

    def expansion_by_id(
        self,
        expansion_id: ExpansionID,
        /,
    ) -> Expansion | None:
        """
        Return one of this series' expansions by ID.

        Parameters
        ----------
        expansion_id : `ExpansionID`
            The expansion to look up.

        Returns
        -------
        `Expansion` | `None`
            The matching expansion, or None if it is not in this series.
        """
        return next((e for e in self.expansions if e.id == expansion_id), None)

    # ── Chronology ────────────────────────────────────────────────────────────

    @property
    def newest_expansion(self) -> Expansion | None:
        """The most recently released expansion, or None if there are none."""
        return self.expansions[-1] if self.expansions else None

    @property
    def oldest_expansion(self) -> Expansion | None:
        """The earliest released expansion, or None if there are none."""
        return self.expansions[0] if self.expansions else None
