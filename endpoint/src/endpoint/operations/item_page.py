from __future__ import annotations
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Iterable


__all__ = (
    "ItemPage",
)


class ItemPage[ItemT](Protocol):
    """Types a page that says where its items are.

    A model whose own field is called something else adds a property.
    """

    @property
    def items(self) -> Iterable[ItemT] | None:
        """Return this page's items, in order."""
        ...
