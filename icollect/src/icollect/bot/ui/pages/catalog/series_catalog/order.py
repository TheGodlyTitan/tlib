from __future__ import annotations
from typing import TYPE_CHECKING

from ....types import OptionsOrder

if TYPE_CHECKING:
    from typing import Sequence
    from api.content import Series


__all__ = (
    "SeriesCatalogOrder",
)


class SeriesCatalogOrder(OptionsOrder):
    """
    Sort orders for the series catalog.

    Each member is its own label. `apply` dispatches on the member rather
    than storing a key function per member, because a `StrEnum` member
    cannot carry one without becoming an alias of its own value.
    """

    RELEASE_DATE_DESC    = "Release Date (Newest)"
    RELEASE_DATE_ASC     = "Release Date (Oldest)"
    EXPANSION_COUNT_DESC = "Expansion Count (Most)"
    EXPANSION_COUNT_ASC  = "Expansion Count (Least)"
    NAME_ASC             = "Name (A-Z)"
    NAME_DESC            = "Name (Z-A)"

    def apply(self, rows: Sequence[Series]) -> list[Series]:
        """
        Return the series in this order.

        Parameters
        ----------
        rows : `Sequence[Series]`
            The series to sort.

        Returns
        -------
        `list[Series]`
            A new sorted list.
        """
        match self:
            case SeriesCatalogOrder.RELEASE_DATE_ASC:
                return sorted(rows, key=lambda s: s.release_date)
            case SeriesCatalogOrder.RELEASE_DATE_DESC:
                return sorted(rows, key=lambda s: s.release_date, reverse=True)
            case SeriesCatalogOrder.EXPANSION_COUNT_ASC:
                return sorted(rows, key=lambda s: s.expansion_count)
            case SeriesCatalogOrder.EXPANSION_COUNT_DESC:
                return sorted(rows, key=lambda s: s.expansion_count, reverse=True)
            case SeriesCatalogOrder.NAME_ASC:
                return sorted(rows, key=lambda s: s.name)
            case SeriesCatalogOrder.NAME_DESC:
                return sorted(rows, key=lambda s: s.name, reverse=True)
        return list(rows)
