from __future__ import annotations
from typing import TYPE_CHECKING

from ..base import ListPage

if TYPE_CHECKING:
    from ..views.catalog import CatalogView


__all__ = (
    "CatalogPage",
)


class CatalogPage(ListPage["CatalogView"]):
    """
    Base for the catalog pages that list rows.

    Everything it does comes from `ListPage`, which `icollect/bot/ui`
    owns because the binder's table lists rows the same way. This
    subclass exists to name the view its pages navigate through, so a
    page reads `self._view` as a `CatalogView` and the six pages keep
    importing their base from one place inside their own extension.
    """
