from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass, field

from .collection import CardCollection
from .stats import CardStats, PrintStats

if TYPE_CHECKING:
    from typing import Mapping
    from lib.enums import CardRarity, SeriesCategory
    from lib.types import (
        SeriesID,
        ExpansionID,
        SetID,
        RarityChances,
    )
    from .card import Card
    from .print import Print
    from .expansion import Expansion
    from .series import Series
    from .category import Category


__all__ = (
    "Set",
)


@dataclass(frozen=True, slots=True, eq=False)
class Set(CardCollection):
    """
    A read-only snapshot of a SetRow, wired into the catalog graph.

    The primary unit for the draw pool: rarity chances are configured per
    set, so this is the level that answers "what can be pulled, and how
    often".

    Rarities are a plain `{CardRarity: chance}` mapping.

    Attributes
    ----------
    id : `SetID`
        Unique identifier.
    name : `str`
        Display name.
    is_subset : `bool`
        Whether this is a subset of its expansion rather than its
        primary set.
    printed_total : `str`
        Official printed total, as a string to allow ``"102+"``.
    weight : `float`
        Draw weight relative to other sets in the expansion.
    rarities : `Mapping[CardRarity, float]`
        Rarity to draw chance. Read-only.
    expansion : `Expansion`
        The owning expansion. Wired during build.
    cards : `tuple[Card, ...]`
        Every card in this set, in collector order. Wired during build.
    prints : `tuple[Print, ...]`
        Every print across those cards. Wired during build.
    """

    # ── Identity ──────────────────────────────────────────────────────────────

    id:   SetID
    name: str

    # ── Metadata ──────────────────────────────────────────────────────────────

    is_subset:     bool
    printed_total: str
    weight:        float

    rarities: Mapping[CardRarity, float] = field(default_factory=dict)

    # ── Graph ─────────────────────────────────────────────────────────────────
    #
    # Wired by the builder's linking pass; see `catalog/builder.py`.

    expansion: Expansion = field(default=None, repr=False)  # type: ignore[assignment]

    cards:  tuple[Card, ...]  = field(default=(), repr=False)
    prints: tuple[Print, ...] = field(default=(), repr=False)

    card_stats:  CardStats  = field(default_factory=CardStats,  repr=False)
    print_stats: PrintStats = field(default_factory=PrintStats, repr=False)

    # ── Ancestors ─────────────────────────────────────────────────────────────

    @property
    def series(self) -> Series:
        """The series this set belongs to."""
        return self.expansion.series

    @property
    def category(self) -> Category:
        """The category this set belongs to."""
        return self.expansion.series.category

    @property
    def expansion_id(self) -> ExpansionID:
        """The owning expansion's ID."""
        return self.expansion.id

    @property
    def series_id(self) -> SeriesID:
        """The owning series' ID."""
        return self.expansion.series.id

    @property
    def category_type(self) -> SeriesCategory:
        """The owning category's `SeriesCategory`."""
        return self.expansion.series.category.type

    # ── Rarities ──────────────────────────────────────────────────────────────

    @property
    def rarity_chances(self) -> RarityChances:
        """
        Rarity to chance, ordered most common first.

        Ordering by chance rather than by enum definition is what makes
        this directly renderable as a pull-rate table.
        """
        return dict(
            sorted(self.rarities.items(), key=lambda kv: kv[1], reverse=True)
        )

    @property
    def rarity_count(self) -> int:
        """Number of configured rarities."""
        return len(self.rarities)

    @property
    def configured_rarities(self) -> frozenset[CardRarity]:
        """
        Every rarity this set declares a chance for.

        Distinct from `rarities_present`, which reports the rarities its
        cards actually carry — a mismatch between the two is a catalog
        error the builder reports.
        """
        return frozenset(self.rarities)

    @property
    def highest_chance_rarity(self) -> tuple[CardRarity, float] | None:
        """
        The (rarity, chance) pair most likely to be pulled, or None when
        the set configures no rarities.

        v1 called `max()` on the mapping unguarded, which raises
        `ValueError` on an empty set — reachable for any set whose
        rarities have not been authored yet.
        """
        if not self.rarities:
            return None
        return max(self.rarities.items(), key=lambda kv: kv[1])

    @property
    def lowest_chance_rarity(self) -> tuple[CardRarity, float] | None:
        """
        The (rarity, chance) pair least likely to be pulled, or None when
        the set configures no rarities.
        """
        if not self.rarities:
            return None
        return min(self.rarities.items(), key=lambda kv: kv[1])

    def chance_of(self, rarity: CardRarity, /) -> float:
        """
        Return the configured draw chance for a rarity.

        Parameters
        ----------
        rarity : `CardRarity`
            The rarity to look up.

        Returns
        -------
        `float`
            The chance, or 0.0 if this set does not configure it.
        """
        return self.rarities.get(rarity, 0.0)

    # ── Cards ─────────────────────────────────────────────────────────────────

    def card_by_number(self, number: str, /) -> Card | None:
        """
        Return the card with the given collector number.

        Parameters
        ----------
        number : `str`
            The collector number to match.

        Returns
        -------
        `Card` | `None`
            The matching card, or None if this set has no such number.
        """
        return next((c for c in self.cards if c.number == number), None)
