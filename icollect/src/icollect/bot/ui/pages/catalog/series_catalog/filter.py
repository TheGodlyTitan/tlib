from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass

from ....types import OptionsFilter

if TYPE_CHECKING:
    from typing import Sequence
    from lib.enums import SeriesEra
    from api.content import Series


__all__ = (
    "SeriesCatalogFilter",
)


@dataclass(frozen=True)
class SeriesCatalogFilter(OptionsFilter["Series"]):
    """
    Active filters for the series catalog.

    One dimension only — a category holds a handful of series per era, and
    anything narrower is better reached by opening the series itself.

    Attributes
    ----------
    era : `SeriesEra` | `None`
        Restrict to one era. None shows every era.
    """

    era: SeriesEra | None = None

    def apply(self, rows: Sequence[Series]) -> list[Series]:
        """
        Return the series this filter admits.

        Parameters
        ----------
        rows : `Sequence[Series]`
            The series to filter.

        Returns
        -------
        `list[Series]`
            The matching series.
        """
        if self.era is None:
            return list(rows)
        return [series for series in rows if series.era is self.era]

    @property
    def is_empty(self) -> bool:
        """Whether no filter is active."""
        return self.era is None
