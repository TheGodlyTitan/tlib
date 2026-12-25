from __future__ import annotations
from typing import TYPE_CHECKING

from lib.enums import CopyGrade

from ...types import OptionsOrder

if TYPE_CHECKING:
    from typing import Callable, Sequence
    from datetime import date
    from lib.types import CardID
    from api.collection import CopyHolding


__all__ = (
    "BinderOrder",
)


type _Key = Callable[[CopyHolding], tuple]
"""A sort key over one copy, as `sorted` takes it."""


def _obtained(row: CopyHolding) -> tuple:
    """
    Sort key placing a copy by when it was obtained.

    The tag breaks a tie, because `obtained_at` carries a server
    default at second granularity and a draw session issues several
    copies within one second. Tags ascend with issuance, so the
    tiebreak points the same way the timestamp does under either
    direction. `CollectionHoldings` sorts the flat list on the same
    pair, which is what makes "newest first" a no-op rather than a
    second opinion.
    """
    copy = row.copy
    return (copy.obtained_at, copy.tag)


def _grade(row: CopyHolding) -> tuple:
    """
    Sort key placing a copy by its grade, ungraded lowest.

    An ungraded copy reads as `CopyGrade.UNGRADED`, which is 0.0, so it
    sorts below a graded one in either direction rather than being
    excluded or treated as perfect.
    """
    grade = row.copy.grade or CopyGrade.UNGRADED
    return (grade.value, row.copy.tag)


def _scarcity(row: CopyHolding) -> tuple:
    """
    Sort key ordering copies from scarcest card to most common.

    Scarcity comes from the set's configured chance for the rarity
    rather than from the rarity enum's declaration order, which is the
    reasoning `CardCatalogOrder` already states: the enum lists every
    rarity the game has ever had in no order of scarcity, while the set
    states exactly how rare each one is within it.
    """
    card = row.card
    return (card.set.chance_of(card.rarity), card.rarity.value, row.copy.tag)


def _collector(rows: Sequence[CopyHolding]) -> _Key:
    """
    Build a sort key putting copies into the order the cards are
    printed in.

    A card's position comes from its expansion's own `cards` tuple,
    which `CatalogBuilder` already sorted into collector order. Reusing
    that position is what keeps the collector-number parsing in one
    place: a number is not always numeric, "SWSH284" and "TG12" are
    both real, and a second implementation of that rule here would be a
    second thing to get wrong. `CollectionHoldings._in_collector_order`
    takes the same position.

    The index is built once per sort over only the expansions the rows
    touch, so the cost is bounded by the content the player holds
    something in rather than by the catalog.

    Parameters
    ----------
    rows : `Sequence[CopyHolding]`
        The copies about to be sorted.

    Returns
    -------
    `_Key`
        A key ordering by series, then expansion, then the card's place
        within it, then the tag.
    """
    positions: dict[CardID, int] = {}
    seen:      set[str]          = set()

    for row in rows:
        expansion = row.card.expansion

        if expansion.id in seen:
            continue

        seen.add(expansion.id)
        positions.update(
            (card.id, index)
            for index, card in enumerate(expansion.cards)
        )

    end = len(positions)

    def key(row: CopyHolding) -> tuple[date, date, int, str]:
        expansion = row.card.expansion
        return (
            expansion.series.release_date,
            expansion.release_date,
            positions.get(row.card.id, end),
            row.copy.tag,
        )

    return key


class BinderOrder(OptionsOrder):
    """
    Sort orders for the copies table.

    Newest first by default, which is the order the holdings already
    build the flat list in: a player opening their binder is most often
    looking for what they just drew.
    """

    OBTAINED_DESC = "Newest First"
    OBTAINED_ASC  = "Oldest First"
    NUMBER_ASC    = "Collector Order"
    RARITY_DESC   = "Rarity (Highest)"
    GRADE_DESC    = "Grade (Highest)"

    def apply(self, rows: Sequence[CopyHolding]) -> list[CopyHolding]:
        """
        Return the copies in this order.

        Parameters
        ----------
        rows : `Sequence[CopyHolding]`
            The copies to sort.

        Returns
        -------
        `list[CopyHolding]`
            A new sorted list. Never sorts in place — the rows may be a
            tuple the holdings own.
        """
        match self:
            case BinderOrder.OBTAINED_DESC:
                return sorted(rows, key=_obtained, reverse=True)
            case BinderOrder.OBTAINED_ASC:
                return sorted(rows, key=_obtained)
            case BinderOrder.NUMBER_ASC:
                return sorted(rows, key=_collector(rows))
            # A *higher* rarity is a *lower* pull chance, so "Highest"
            # sorts the key ascending.
            case BinderOrder.RARITY_DESC:
                return sorted(rows, key=_scarcity)
            case BinderOrder.GRADE_DESC:
                return sorted(rows, key=_grade, reverse=True)
        return list(rows)
