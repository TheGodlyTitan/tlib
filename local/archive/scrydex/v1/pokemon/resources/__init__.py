"""The Pokémon resources, one module each.

Four of them, which is every Pokémon endpoint in api-endpoints.md that the
plan can reach. Price history is the one that is absent, and it is absent
by decision: the endpoint needs Growth and the development plan is Starter,
so it could not be built, captured or tested (D-12).

What each resource may be asked for is its base classes rather than a
table: ``cards`` serves a collection and a per-expansion collection,
``expansions`` serves a collection, and ``sealed`` and ``listings`` serve
one record at a time.
"""

from .cards import PokemonCardsResource
from .expansions import PokemonExpansionsResource
from .listings import PokemonListingsResource
from .sealed import PokemonSealedResource

__all__ = (
    "PokemonCardsResource",
    "PokemonExpansionsResource",
    "PokemonListingsResource",
    "PokemonSealedResource",
)
