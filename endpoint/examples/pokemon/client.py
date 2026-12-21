"""Holds the PokéAPI client: a read-only graph of linked entities."""
from __future__ import annotations
from typing import TYPE_CHECKING, Annotated

from endpoint import (
    StdlibAdapter,
    namespace,
    operation,
    Namespace,
    OpMethod,
    paginate,
    Client,
    Query,
)

from .models import Ability, Move, Page, Pokemon, Reference, Species

if TYPE_CHECKING:
    from collections.abc import Iterator


__all__ = (
    "PokemonNamespace",
    "SpeciesNamespace",
    "Abilities",
    "PokeAPI",
    "Moves",
)


class PokemonNamespace(Namespace[Pokemon]):
    """Pokémon, by name or national number."""

    PATH = "/pokemon"

    @operation(OpMethod.GET, "/")
    def list(
        self,
        limit:  Annotated[int, Query()] = 20,
        offset: Annotated[int, Query()] = 0,
    ) -> Page: ...

    @operation(OpMethod.GET, "/{key}")
    def retrieve(self, key: str | int) -> Pokemon: ...


class SpeciesNamespace(Namespace[Species]):
    """Species, by name or national number."""

    PATH = "/pokemon-species"

    @operation(OpMethod.GET, "/{key}")
    def retrieve(self, key: str | int) -> Species: ...


class Abilities(Namespace[Ability]):
    """Abilities, by name or number."""

    PATH = "/ability"

    @operation(OpMethod.GET, "/{key}")
    def retrieve(self, key: str | int) -> Ability: ...


class Moves(Namespace[Move]):
    """Moves, by name or number."""

    PATH = "/move"

    @operation(OpMethod.GET, "/{key}")
    def retrieve(self, key: str | int) -> Move: ...


class PokeAPI(Client):
    """The PokéAPI, blocking and unauthenticated.

    Examples
    --------
    .. code-block:: python

        with PokeAPI() as api:
            pikachu = api.pokemon.retrieve("pikachu")
            species = api.resolve(pikachu.species, Species)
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

    def resolve[T](self, reference: Reference, model: type[T]) -> T:
        """Return the entity one reference points to."""
        return self.follow(reference.url, model)

    def pages(self, limit: int = 100) -> Iterator[Page]:
        """Yield every page of the Pokémon listing."""
        return paginate(
            first = self.pokemon.list(limit=limit),
            token = lambda page: page.next,
            fetch = lambda url: self.follow(url, Page),
        )
