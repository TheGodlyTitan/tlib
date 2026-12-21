from __future__ import annotations
from typing import TYPE_CHECKING
import re

from ....types import OptionsOrder

if TYPE_CHECKING:
    from typing import Sequence
    from api.content import Card


__all__ = (
    "CardCatalogOrder",
)

# Collector numbers are strings, and not always numeric: "4", "4/102",
# "SWSH284", "TG12", "H5". Sorting them as text puts "10" before "2", so
# a number is split into its letter prefix and its digits, and compared
# prefix-first.
_NUMBER = re.compile(r"^([A-Za-z]*)0*(\d+)")


def _number_key(card: Card) -> tuple[str, int, str]:
    """
    Sort key for a collector number.

    Returns
    -------
    `tuple[str, int, str]`
        Letter prefix, numeric part, then the raw number as a tiebreaker
        for anything the pattern cannot parse — those sort together at the
        end of their prefix group rather than raising.
    """
    match = _NUMBER.match(card.number)
    if match is None:
        return ("", 0, card.number)
    return (match.group(1).upper(), int(match.group(2)), card.number)


class CardCatalogOrder(OptionsOrder):
    """
    Sort orders for the card catalog.
    """

    NUMBER_ASC  = "No. (Ascending)"
    NUMBER_DESC = "No. (Descending)"
    NAME_ASC    = "Name (A-Z)"
    NAME_DESC   = "Name (Z-A)"
    RARITY_DESC = "Rarity (Highest)"
    RARITY_ASC  = "Rarity (Lowest)"

    def apply(self, rows: Sequence[Card]) -> list[Card]:
        """
        Return the cards in this order.

        Parameters
        ----------
        rows : `Sequence[Card]`
            The cards to sort.

        Returns
        -------
        `list[Card]`
            A new sorted list.
        """
        match self:
            case CardCatalogOrder.NUMBER_ASC:
                return sorted(rows, key=_number_key)
            case CardCatalogOrder.NUMBER_DESC:
                return sorted(rows, key=_number_key, reverse=True)
            case CardCatalogOrder.NAME_ASC:
                return sorted(rows, key=lambda c: c.name)
            case CardCatalogOrder.NAME_DESC:
                return sorted(rows, key=lambda c: c.name, reverse=True)
            # A *higher* rarity is a *lower* pull chance, so "Highest"
            # sorts the key ascending. Getting this backwards is the easy
            # mistake, hence the explicit naming below.
            case CardCatalogOrder.RARITY_DESC:
                return sorted(rows, key=self._scarcity_key)
            case CardCatalogOrder.RARITY_ASC:
                return sorted(rows, key=self._scarcity_key, reverse=True)
        return list(rows)

    @staticmethod
    def _scarcity_key(card: Card) -> tuple[float, str]:
        """
        Sort key ordering cards from scarcest to most common.

        Scarcity comes from the set's configured chance for the rarity, not
        from the rarity enum's declaration order: the enum lists every
        rarity the game has ever had, in no order of scarcity, while the
        set states exactly how rare each one is within it. A rarity the set
        configures no chance for scores 0 and so sorts as the scarcest,
        which is the right guess for an unconfigured secret rare.
        """
        return (card.set.chance_of(card.rarity), card.rarity.value)
