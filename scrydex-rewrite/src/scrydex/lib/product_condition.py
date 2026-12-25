from __future__ import annotations

from .enums import ScrydexEnum


__all__ = (
    "ProductCondition",
)


class ProductCondition(ScrydexEnum):
    """The condition associated with a sealed product price."""

    # The meaning of "U" is undocumented.
    U = "U"
