from __future__ import annotations

from .product_price import OnePieceProductPrice
from scrydex.one_piece import ProductVariant
from .base import OnePieceModel


__all__ = (
    "OnePieceProductVariant",
)


class OnePieceProductVariant(OnePieceModel):
    """One printing of a One Piece sealed product, with its prices."""

    name:   ProductVariant
    prices: list[OnePieceProductPrice]
