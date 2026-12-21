"""The Pokémon listings resource. Five declarations and nothing else."""

from __future__ import annotations

from ...cache import CacheTier
from ...resources import Resource
from ..models import PokemonListing

__all__ = ("PokemonListingsResource",)


class PokemonListingsResource(Resource[PokemonListing]):
    """``GET /pokemon/v1/listings/{id}``. Pokémon only, per the matrix.

    The short tier, which is cache.md's row for prices, listings and market
    values: a listing is a live marketplace fact and expires on the
    configured TTL, unlike every other Pokémon resource.

    Its model has never met a real response — see
    :class:`~scrydex.pokemon.PokemonListing`, which says so, and roadmap
    Open Question 22.
    """

    path     = "pokemon/v1/listings"
    model    = PokemonListing
    tier     = CacheTier.SHORT
    credits  = 1
    requires = None
