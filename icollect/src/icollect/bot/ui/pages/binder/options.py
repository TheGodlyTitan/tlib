from __future__ import annotations
from dataclasses import (
    dataclass,
    field,
)

from ...types import CatalogOptions

from .filter import BinderFilter
from .order  import BinderOrder


__all__ = (
    "BinderOptions",
)


@dataclass(frozen=True)
class BinderOptions(CatalogOptions["CopyHolding"]):
    """
    Filter and sort state for the copies table.

    Newest first by default, because a player opening their binder is
    most often looking for what they just drew. That is also the order
    the holdings build the flat list in, so the default costs no sort.
    """

    filters: BinderFilter = field(default_factory=BinderFilter)
    order:   BinderOrder  = BinderOrder.OBTAINED_DESC
