from __future__ import annotations
from dataclasses import (
    dataclass,
    field,
)

from ....types import CatalogOptions

from .filter import CardCatalogFilter
from .order  import CardCatalogOrder


__all__ = (
    "CardCatalogOptions",
)


@dataclass(frozen=True)
class CardCatalogOptions(CatalogOptions["Card"]):
    """
    Filter and sort state for the card catalog.

    Collector-number order by default, because that is the order the cards
    are printed in and the order a user reads a set list in.
    """

    filters: CardCatalogFilter = field(default_factory=CardCatalogFilter)
    order:   CardCatalogOrder  = CardCatalogOrder.NUMBER_ASC
