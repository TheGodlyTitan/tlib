from __future__ import annotations

from .product_price import PokemonProductPrice
from scrydex.pokemon import ProductVariant
from .base import PokemonModel


__all__ = (
    "PokemonProductVariant",
)


class PokemonProductVariant(PokemonModel):
    """One printing of a Pokemon TCG sealed product, with its prices."""

    name:       ProductVariant
    prices:     list[PokemonProductPrice]
