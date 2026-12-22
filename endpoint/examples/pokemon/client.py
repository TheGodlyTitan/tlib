"""Holds the PokéAPI client: a read-only graph of linked entities."""
from __future__ import annotations
from typing import Annotated

from endpoint import (
    type_argument,
    StdlibAdapter,
    namespace,
    operation,
    Namespace,
    Client,
    Query,
)

from .models import Ability, Move, Page, Pokemon, Reference, Species

__all__ = (
    "PokemonNamespace",
    "SpeciesNamespace",
    "Collection",
    "Abilities",
    "PokeAPI",
    "Moves",
)


class Collection[EntityT](Namespace[EntityT]):
    """What every collection has: a listing of references, and one entity."""

    @operation.get("/", next_page=lambda page, sent: page.next)
    def list(
        self,
        limit:  Annotated[int, Query()] = 20,
        offset: Annotated[int, Query()] = 0,
    ) -> Page[EntityT]: ...

    @operation.get("/{key}")
    def retrieve(self, key: str | int) -> EntityT: ...


class PokemonNamespace(Collection[Pokemon]):
    """Pokémon, by name or national number."""

    PATH = "/pokemon"


class SpeciesNamespace(Collection[Species]):
    """Species, by name or national number."""

    PATH = "/pokemon-species"


class Abilities(Collection[Ability]):
    """Abilities, by name or number."""

    PATH = "/ability"


class Moves(Collection[Move]):
    """Moves, by name or number."""

    PATH = "/move"


class PokeAPI(Client):
    """The PokéAPI, blocking and unauthenticated.

    Examples
    --------
    .. code-block:: python

        with PokeAPI() as api:
            pikachu = api.pokemon.retrieve("pikachu")
            species = api.resolve(pikachu.species)
    """

    HOST    = "https://pokeapi.co/api/v2"
    ADAPTER = StdlibAdapter

    @namespace()
    def pokemon(self) -> PokemonNamespace: ...

    @namespace()
    def species(self) -> SpeciesNamespace: ...

    @namespace()
    def abilities(self) -> Abilities: ...

    @namespace()
    def moves(self) -> Moves: ...

    def resolve[T](self, reference: Reference[T]) -> T:
        """Return the entity one reference points to."""
        model: type[T] = type_argument(reference, Reference)
        return self.follow(reference.url, model)
