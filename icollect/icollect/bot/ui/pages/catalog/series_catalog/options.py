from __future__ import annotations
from dataclasses import (
    dataclass,
    field,
)

from ....types import CatalogOptions

from .filter import SeriesCatalogFilter
from .order  import SeriesCatalogOrder


__all__ = (
    "SeriesCatalogOptions",
)


@dataclass(frozen=True)
class SeriesCatalogOptions(CatalogOptions["Series"]):
    """
    Filter and sort state for the series catalog.

    Newest series first by default: a user opening a category is far more
    likely to be looking for recent content than for Base Set.
    """

    filters: SeriesCatalogFilter = field(default_factory=SeriesCatalogFilter)
    order:   SeriesCatalogOrder  = SeriesCatalogOrder.RELEASE_DATE_DESC
