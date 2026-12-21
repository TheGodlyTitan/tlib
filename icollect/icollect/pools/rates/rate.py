from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass

if TYPE_CHECKING:
    from lib.enums import CardRarity
    from lib.types import (
        SeriesID,
        ExpansionID,
        PrintID,
        CardID,
        SetID,
    )


__all__ = (
    "PrintRate",
    "SetRate",
)


# Both rate records live in one module. v1 gave each its own file, which
# meant two imports and two files to open to compare the two halves of one
# idea — they share a shape (identity, then the same cumulative rates from
# the inside out) and are only ever produced together, by one walk.


@dataclass(frozen=True, slots=True)
class PrintRate:
    """
    One eligible print's cumulative rate breakdown, plus enough identity
    for either a built pool or a report row to be derived from it.

    Each rate is cumulative from the named level outward, not the raw
    factor at that level: `set_rate` is the odds of this print given that
    the set was picked, so it already includes the rarity and card steps.

    Attributes
    ----------
    print_id : `PrintID`
        The print this rate belongs to.
    card_id : `CardID`
        The print's parent card.
    name : `str`
        Display name — the card's name with the variant in brackets.
        Taken from `Print.name` rather than recomposed. v1 carried
        `card_name` and `variant` separately and the reporter rebuilt the
        string itself, duplicating a rule the print already owned.
    rarity : `CardRarity`
        The parent card's rarity.
    set_id : `SetID`
        The set this print belongs to.
    expansion_id : `ExpansionID`
        The expansion this print belongs to.
    series_id : `SeriesID`
        The series this print belongs to.
    card_rate : `float`
        P(print | card).
    rarity_rate : `float`
        P(card | rarity) x P(print | card).
    set_rate : `float`
        P(rarity | set) x P(card | rarity) x P(print | card).
    global_rate : `float`
        The full compound probability — this print's true odds.
    """

    # ── Identity ──────────────────────────────────────────────────────────────

    print_id: PrintID
    card_id:  CardID
    name:     str
    rarity:   CardRarity

    # ── Ancestry ──────────────────────────────────────────────────────────────

    set_id:       SetID
    expansion_id: ExpansionID
    series_id:    SeriesID

    # ── Rates ─────────────────────────────────────────────────────────────────

    card_rate:   float
    rarity_rate: float
    set_rate:    float
    global_rate: float

    @property
    def is_drawable(self) -> bool:
        """Whether this print can actually come up in a roll."""
        return self.global_rate > 0


@dataclass(frozen=True, slots=True)
class SetRate:
    """
    One visited set's cumulative rate breakdown — the set-level mirror of
    `PrintRate`.

    Attributes
    ----------
    set_id : `SetID`
        The set this rate belongs to.
    expansion_id : `ExpansionID`
        The expansion this set belongs to.
    series_id : `SeriesID`
        The series this set belongs to.
    name : `str`
        The set's name.
    expansion_rate : `float`
        P(set | expansion).
    series_rate : `float`
        P(expansion | series) x P(set | expansion).
    global_rate : `float`
        The full compound probability — this set's true odds.
    """

    # ── Identity ──────────────────────────────────────────────────────────────

    set_id:       SetID
    expansion_id: ExpansionID
    series_id:    SeriesID
    name:         str

    # ── Rates ─────────────────────────────────────────────────────────────────

    expansion_rate: float
    series_rate:    float
    global_rate:    float
