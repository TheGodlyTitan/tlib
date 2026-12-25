from __future__ import annotations
from .base import PokemonModel
from scrydex.models import ProductEntity
from .product_variant import PokemonProductVariant
from .expansion import PokemonExpansion
from scrydex.pokemon import ProductType
from scrydex.models import CardImage


__all__ = (
    "PokemonProduct",
)


class PokemonProduct(ProductEntity, PokemonModel):
    """One Pokemon TCG sealed product, as the API serves it."""

    id:                     str
    name:                   str
    type:                   ProductType
    description:            str | None
    images:                 list[CardImage[PokemonModel]]
    expansion:              PokemonExpansion
    expansion_sort_order:   int
    variants:               list[PokemonProductVariant]
