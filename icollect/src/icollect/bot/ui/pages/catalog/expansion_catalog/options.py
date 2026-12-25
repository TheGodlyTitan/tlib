from __future__ import annotations
from dataclasses import (
    dataclass,
    field,
)

from ....types import CatalogOptions

from .filter import ExpansionCatalogFilter
from .order  import ExpansionCatalogOrder


__all__ = (
    "ExpansionCatalogOptions",
)


@dataclass(frozen=True)
class ExpansionCatalogOptions(CatalogOptions["Expansion"]):
    """
    Filter and sort state for the expansion catalog.
    """

    filters: ExpansionCatalogFilter = field(default_factory=ExpansionCatalogFilter)
    order:   ExpansionCatalogOrder  = ExpansionCatalogOrder.RELEASE_DATE_DESC
