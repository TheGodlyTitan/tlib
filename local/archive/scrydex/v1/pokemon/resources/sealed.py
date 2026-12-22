"""The Pokémon sealed-products resource. Five declarations and nothing else."""

from __future__ import annotations

from ...cache import CacheTier
from ...resources import Resource
from ..models import PokemonProduct

__all__ = ("PokemonSealedResource",)


class PokemonSealedResource(Resource[PokemonProduct]):
    """``GET /pokemon/v1/sealed/{id}``. One record at a time, and no more.

    No ``all()``: api-endpoints.md records the identifier form and no
    collection beside it, and a resource class must not offer an endpoint
    the API does not serve — a 404 that cost a credit is exactly what the
    missing mixin prevents.
    """

    path = "pokemon/v1/sealed"
    model = PokemonProduct
    tier = CacheTier.LONG
    credits = 1
    requires = None
