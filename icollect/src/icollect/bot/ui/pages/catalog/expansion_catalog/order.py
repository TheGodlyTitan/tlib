from __future__ import annotations
from typing import TYPE_CHECKING

from ....types import OptionsOrder

if TYPE_CHECKING:
    from typing import Sequence
    from api.content import Expansion


__all__ = (
    "ExpansionCatalogOrder",
)


class ExpansionCatalogOrder(OptionsOrder):
    """
    Sort orders for the expansion catalog.
    """

    RELEASE_DATE_DESC = "Release Date (Newest)"
    RELEASE_DATE_ASC  = "Release Date (Oldest)"
    CARD_COUNT_DESC   = "Card Count (Most)"
    CARD_COUNT_ASC    = "Card Count (Least)"
    NAME_ASC          = "Name (A-Z)"
    NAME_DESC         = "Name (Z-A)"

    def apply(self, rows: Sequence[Expansion]) -> list[Expansion]:
        """
        Return the expansions in this order.

        Parameters
        ----------
        rows : `Sequence[Expansion]`
            The expansions to sort.

        Returns
        -------
        `list[Expansion]`
            A new sorted list.
        """
        match self:
            case ExpansionCatalogOrder.RELEASE_DATE_ASC:
                return sorted(rows, key=lambda e: e.release_date)
            case ExpansionCatalogOrder.RELEASE_DATE_DESC:
                return sorted(rows, key=lambda e: e.release_date, reverse=True)
            case ExpansionCatalogOrder.CARD_COUNT_ASC:
                return sorted(rows, key=lambda e: e.card_count)
            case ExpansionCatalogOrder.CARD_COUNT_DESC:
                return sorted(rows, key=lambda e: e.card_count, reverse=True)
            case ExpansionCatalogOrder.NAME_ASC:
                return sorted(rows, key=lambda e: e.name)
            case ExpansionCatalogOrder.NAME_DESC:
                return sorted(rows, key=lambda e: e.name, reverse=True)
        return list(rows)
