from __future__ import annotations
from .product_variant import OnePieceProductVariant
from .expansion import OnePieceExpansion
from scrydex.one_piece import ProductType
from .base import OnePieceModel
from scrydex.models import ProductEntity
from scrydex.models import CardImage


__all__ = (
    "OnePieceProduct",
)


class OnePieceProduct(ProductEntity, OnePieceModel):
    """One One Piece Card Game sealed product, as the API serves it."""

    id:                     str
    name:                   str
    type:                   ProductType | None
    description:            str | None
    images:                 list[CardImage[OnePieceModel]]
    expansion:              OnePieceExpansion
    expansion_sort_order:   int
    variants:               list[OnePieceProductVariant]
