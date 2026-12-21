"""The Pokémon cards resource. Five declarations and nothing else."""

from __future__ import annotations

from ...cache import CacheTier
from ...resources import CollectionMixin, ExpansionCardsMixin
from ..models import PokemonCard


__all__ = ("PokemonCardsResource",)


class PokemonCardsResource(
    CollectionMixin[PokemonCard], 
    ExpansionCardsMixin[PokemonCard]
):
    """``GET /pokemon/v1/cards[/{id}]``, and the language variants of it.

    The two bases are what api-endpoints.md's matrix says Pokémon serves:
    the cards collection, and cards by expansion. Both reach
    :class:`~scrydex.resources.Resource` and neither adds a sixth
    declaration — the methods they bring need the path, the model and the
    tier already stated below.

    ``credits`` is usage.md's table and ``tier`` is cache.md's: a card
    costs one credit, a page of them costs one credit too, and neither
    expires.
    """

    path = "pokemon/v1/cards"
    model = PokemonCard
    tier = CacheTier.LONG
    credits = 1
    requires = None
    