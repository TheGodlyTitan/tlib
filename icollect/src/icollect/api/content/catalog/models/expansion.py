from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass, field

from .collection import CardCollection
from .stats import CardStats, PrintStats

if TYPE_CHECKING:
    from datetime import date
    from lib.enums import ExpansionType, SeriesCategory, CardRarity
    from lib.types import SeriesID, ExpansionID
    from .card import Card
    from .print import Print
    from .set import Set
    from .series import Series
    from .category import Category


__all__ = (
    "Expansion",
)


@dataclass(frozen=True, slots=True, eq=False)
class Expansion(CardCollection):
    """
    A read-only snapshot of an ExpansionRow, wired into the catalog graph.

    Groups one or more sets — typically a primary set plus any subsets.
    Cards belong to sets, not directly to expansions, but `cards` and
    `prints` here are pre-flattened across every set so a caller never
    has to walk two levels to count or scan them.

    Attributes
    ----------
    id : `ExpansionID`
        Unique identifier.
    name : `str`
        Display name.
    code : `str`
        Official set code assigned by the Pokemon Company.
    type : `ExpansionType`
        Regular, special, energy or promo.
    release_date : `date`
        First release date.
    weight : `float`
        Draw weight relative to other expansions in the series.
    symbol_url, logo_url : `str` | `None`
        Expansion imagery.
    series : `Series`
        The owning series. Wired during build.
    sets : `tuple[Set, ...]`
        Every set in this expansion, primary first. Wired during build.
    cards : `tuple[Card, ...]`
        Every card across those sets. Wired during build.
    prints : `tuple[Print, ...]`
        Every print across those cards. Wired during build.
    """

    # ── Identity ──────────────────────────────────────────────────────────────

    id:   ExpansionID
    name: str
    code: str
    type: ExpansionType

    # ── Metadata ──────────────────────────────────────────────────────────────

    release_date: date
    weight:       float
    symbol_url:   str | None
    logo_url:     str | None

    # ── Graph ─────────────────────────────────────────────────────────────────
    #
    # Wired by the builder's linking pass; see `catalog/builder.py`.

    series: Series = field(default=None, repr=False)  # type: ignore[assignment]

    sets:   tuple[Set, ...]   = field(default=(), repr=False)
    cards:  tuple[Card, ...]  = field(default=(), repr=False)
    prints: tuple[Print, ...] = field(default=(), repr=False)

    card_stats:  CardStats  = field(default_factory=CardStats,  repr=False)
    print_stats: PrintStats = field(default_factory=PrintStats, repr=False)

    # ── Ancestors ─────────────────────────────────────────────────────────────

    @property
    def category(self) -> Category:
        """The category this expansion belongs to."""
        return self.series.category

    @property
    def series_id(self) -> SeriesID:
        """The owning series' ID."""
        return self.series.id

    @property
    def category_type(self) -> SeriesCategory:
        """The owning category's `SeriesCategory`."""
        return self.series.category.type

    # ── Sets ──────────────────────────────────────────────────────────────────

    @property
    def set_count(self) -> int:
        """Number of sets in this expansion."""
        return len(self.sets)

    @property
    def primary_set(self) -> Set | None:
        """
        The expansion's primary (non-subset) set, or None if it has none.

        v1 used a bare `next(...)`, which raises `StopIteration` for an
        expansion made entirely of subsets. The builder now reports that
        as a catalog error, and this returns None rather than raising
        from inside a generator.
        """
        return next((s for s in self.sets if not s.is_subset), None)

    @property
    def subsets(self) -> tuple[Set, ...]:
        """Every subset in this expansion."""
        return tuple(s for s in self.sets if s.is_subset)

    @property
    def subset_count(self) -> int:
        """Number of subsets."""
        return len(self.subsets)

    @property
    def has_subsets(self) -> bool:
        """Whether this expansion has any subsets."""
        return any(s.is_subset for s in self.sets)

    def set_by_id(self, set_id: ExpansionID, /) -> Set | None:
        """
        Return one of this expansion's sets by ID.

        Parameters
        ----------
        set_id : `SetID`
            The set to look up.

        Returns
        -------
        `Set` | `None`
            The matching set, or None if it is not in this expansion.
        """
        return next((s for s in self.sets if s.id == set_id), None)

    # ── Type ──────────────────────────────────────────────────────────────────

    @property
    def is_regular(self) -> bool:
        """Whether this is a regular expansion."""
        return self.type.is_regular

    @property
    def is_special(self) -> bool:
        """Whether this is a special expansion."""
        return self.type.is_special

    @property
    def is_promo(self) -> bool:
        """Whether this is a promotional expansion."""
        return self.type.is_promo

    @property
    def is_energy(self) -> bool:
        """Whether this is an energy expansion."""
        return self.type.is_energy

    # ── Rarities ──────────────────────────────────────────────────────────────

    @property
    def configured_rarities(self) -> frozenset[CardRarity]:
        """Every rarity configured across this expansion's sets."""
        return frozenset(
            rarity for s in self.sets for rarity in s.rarities
        )
