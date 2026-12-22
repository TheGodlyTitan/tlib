"""The Pokémon expansions resource. Five declarations and nothing else."""

from __future__ import annotations

from ...cache import CacheTier
from ...resources import CollectionMixin
from ..models import PokemonExpansion

__all__ = ("PokemonExpansionsResource",)


class PokemonExpansionsResource(CollectionMixin[PokemonExpansion]):
    """``GET /pokemon/v1/expansions[/{id}]``.

    A collection, so it inherits ``all()``; no sub-resource of its own, so
    it does not inherit ``by_expansion()`` — the cards *of* an expansion
    are a cards endpoint and belong to the cards resource.
    """

    path     = "pokemon/v1/expansions"
    model    = PokemonExpansion
    tier     = CacheTier.LONG
    credits  = 1
    requires = None
