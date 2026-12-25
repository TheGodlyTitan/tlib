from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass, field

if TYPE_CHECKING:
    from lib.enums import (
        SeriesCategory,
        CardSupertype,
        CardSubtypes,
        CardEnergy,
        CardRarity,
    )
    from lib.types import (
        SeriesID,
        ExpansionID,
        SetID,
        CardID,
    )
    from .print import Print
    from .set import Set
    from .expansion import Expansion
    from .series import Series


__all__ = (
    "Card",
)


@dataclass(frozen=True, slots=True, eq=False)
class Card:
    """
    A read-only snapshot of a CardRow, wired into the catalog graph.

    Everything above and below a card is reachable by attribute:
    `card.set.expansion.series` upward, `card.prints` and
    `card.primary_print` downward. v1 stored `series_id` / `series_name`
    and friends as denormalised strings, so a caller who wanted the
    series *object* still had to go back to the store with the ID; here
    the object is the field and the IDs are properties over it.

    Not a `CardCollection`: a card holds prints, not cards.

    Attributes
    ----------
    id : `CardID`
        Unique identifier — ``"{expansion}-{number}"``.
    name : `str`
        Display name.
    number : `str`
        Collector number within the set.
    rarity : `CardRarity`
        This card's rarity.
    supertype : `CardSupertype`
        Pokemon, Trainer or Energy.
    subtypes : `CardSubtypes`
        Bitmask of subtypes.
    energy : `CardEnergy`
        Bitmask of energy types.
    is_secret : `bool`
        Whether numbered beyond the official set total.
    weight : `float`
        Draw weight relative to other cards of the same rarity.
    image_url : `str` | `None`
        Card artwork.
    artist : `str` | `None`
        Illustrator credit.
    pokedex : `tuple[int, ...]`
        Pokedex numbers featured. More than one for TAG TEAM and
        multi-Pokemon cards.
    set : `Set`
        The owning set. Wired during build.
    prints : `tuple[Print, ...]`
        Every print of this card, ordered by descending draw chance.
        Wired during build.
    """

    # ── Identity ──────────────────────────────────────────────────────────────

    id:     CardID
    name:   str
    number: str

    # ── Metadata ──────────────────────────────────────────────────────────────

    rarity:    CardRarity
    supertype: CardSupertype
    subtypes:  CardSubtypes
    energy:    CardEnergy
    is_secret: bool
    weight:    float
    image_url: str | None
    artist:    str | None

    pokedex: tuple[int, ...] = ()

    # ── Graph ─────────────────────────────────────────────────────────────────
    #
    # Wired by the builder's linking pass; see `catalog/builder.py`.

    set:    Set = field(default=None, repr=False)  # type: ignore[assignment]
    prints: tuple[Print, ...] = field(default=(), repr=False)

    # ── Ancestors ─────────────────────────────────────────────────────────────

    @property
    def expansion(self) -> Expansion:
        """The expansion this card belongs to."""
        return self.set.expansion

    @property
    def series(self) -> Series:
        """The series this card belongs to."""
        return self.set.expansion.series

    @property
    def category(self) -> SeriesCategory:
        """The category this card belongs to."""
        return self.set.series.category_type
    
    @property
    def set_id(self) -> SetID:
        """The owning set's ID."""
        return self.set.id

    @property
    def expansion_id(self) -> ExpansionID:
        """The owning expansion's ID."""
        return self.set.expansion.id

    @property
    def series_id(self) -> SeriesID:
        """The owning series' ID."""
        return self.set.expansion.series.id

    # ── Classification ────────────────────────────────────────────────────────

    @property
    def has_special_number(self) -> bool:
        """Whether the collector number is non-numeric."""
        return not self.number.isdigit()

    @property
    def is_multi_energy(self) -> bool:
        """Whether this card carries more than one energy type."""
        return len(self.energies) > 1

    @property
    def is_multi_pokemon(self) -> bool:
        """Whether this card features more than one Pokemon."""
        return len(self.pokedex) > 1

    @property
    def energies(self) -> tuple[CardEnergy, ...]:
        """This card's energy types, split out of the bitmask."""
        return tuple(self.energy)

    @property
    def subtype_labels(self) -> tuple[str, ...]:
        """
        Display labels for every subtype set on this card.

        v1 called `subtypes.display_labels()`, which does not exist on
        `CardSubtypes` — the property is `labels`.
        """
        return tuple(self.subtypes.labels)

    # ── Prints ────────────────────────────────────────────────────────────────

    @property
    def print_count(self) -> int:
        """Total number of prints of this card."""
        return len(self.prints)

    @property
    def primary_print(self) -> Print | None:
        """
        The print with no variant label, or None if the card has none.

        v1 declared this as returning `Print` and implemented it
        with a bare `next(...)`, which raises `StopIteration` for a card
        whose prints are all variants. A missing primary print is a
        catalog error the builder now reports by name, so callers here
        get None rather than an exception from inside a generator.
        """
        return next((p for p in self.prints if p.is_primary), None)

    @property
    def variant_prints(self) -> tuple[Print, ...]:
        """Every print of this card carrying a variant label."""
        return tuple(p for p in self.prints if not p.is_primary)

    @property
    def variant_print_count(self) -> int:
        """Number of variant prints of this card."""
        return len(self.variant_prints)

    @property
    def promo_prints(self) -> tuple[Print, ...]:
        """Every promotional print of this card."""
        return tuple(p for p in self.prints if p.flags.is_promo)

    @property
    def error_prints(self) -> tuple[Print, ...]:
        """Every error or misprint print of this card."""
        return tuple(p for p in self.prints if p.flags.is_error)

    @property
    def chase_prints(self) -> tuple[Print, ...]:
        """Every chase print of this card."""
        return tuple(p for p in self.prints if p.flags.is_chase)

    def print_by_variant(self, variant: str | None, /) -> Print | None:
        """
        Return this card's print with the given variant label.

        Parameters
        ----------
        variant : `str` | `None`
            The label to match. None returns the primary print.

        Returns
        -------
        `Print` | `None`
            The matching print, or None if the card has no such variant.
        """
        return next((p for p in self.prints if p.variant == variant), None)
