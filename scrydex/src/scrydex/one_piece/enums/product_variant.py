from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "ProductVariant",
)


class ProductVariant(ScrydexEnum):
    """Which printing of a sealed product a price belongs to.

    Notes
    -----
    The members are not a list read off the API, as `ProductType`'s are
    not. A value missing here is logged and kept as its raw string, per
    `ScrydexEnum`.
    """

    NORMAL = "normal"
