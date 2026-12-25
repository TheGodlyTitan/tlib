from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass

if TYPE_CHECKING:
    from database.models import CardCopy
    from api.content import (
        Expansion,
        Series,
        Print,
        Card,
    )


__all__ = (
    "ExpansionHolding",
    "SeriesHolding",
    "CardHolding",
    "CopyHolding",
)


@dataclass(frozen=True, slots=True)
class SeriesHolding:
    """
    What a player holds within one series.

    Attributes
    ----------
    copies : `int`
        Copies held across every card in the series.
    cards : `int`
        Distinct cards held. Never zero: a series the player holds
        nothing in is not in the binder at all.
    """

    series: Series
    copies: int
    cards:  int


@dataclass(frozen=True, slots=True)
class ExpansionHolding:
    """
    What a player holds within one expansion.

    Attributes
    ----------
    copies : `int`
        Copies held across every card in the expansion.
    cards : `int`
        Distinct cards held. Never zero.
    """

    expansion: Expansion
    copies:    int
    cards:     int


@dataclass(frozen=True, slots=True)
class CardHolding:
    """
    What a player holds of one card, down to each of its prints.

    Attributes
    ----------
    copies : `int`
        Copies held across every print of the card.
    prints : `tuple[tuple[Print, int], ...]`
        Every print of the card paired with how many are held, primary
        print first and variants after it in catalog order. An unheld
        print is present with a count of zero.
    """

    card:   Card
    copies: int
    prints: tuple[tuple[Print, int], ...]

    @property
    def print_count(self) -> int:
        """How many of the card's prints are held at least once."""
        return sum(1 for _, copies in self.prints if copies)

    @property
    def is_complete(self) -> bool:
        """Whether every print of the card is held at least once."""
        return all(copies for _, copies in self.prints)


@dataclass(frozen=True, slots=True)
class CopyHolding:
    """
    One copy a player owns, paired with the print it is a copy of.

    Attributes
    ----------
    copy : `CardCopy`
        The owned row itself — tag, grade, state, source, print
        sequence and the two timestamps. The session is built with
        `expire_on_commit=False`, so it keeps answering after the
        service's transaction closes.
    print : `Print`
        The print this is a copy of, resolved against the catalog. The
        card, expansion and series above it are reached from here.
    """

    copy:  CardCopy
    print: Print

    @property
    def card(self) -> Card:
        """The card the print belongs to."""
        return self.print.card
