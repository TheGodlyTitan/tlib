"""Covers the PokéAPI example and one contract across model libraries."""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict

import msgspec
import pydantic
import pytest

from endpoint import (
    ResponseValidationError,
    AdapterRegistry,
    PaginationError,
    NotFoundError,
    namespace,
    operation,
    Namespace,
    OpMethod,
    Client,
)
from endpoint.testing import MockTransport, Route
from pokemon import PokeAPI, Species


FIXTURES = Path(__file__).parents[1] / "examples" / "pokemon" / "fixtures"
V2       = "/api/v2"


def answer(path: str, name: str) -> Route:
    """Return a route serving one captured fixture."""
    return Route(
        "GET", f"{V2}{path}", 200, (FIXTURES / f"{name}.json").read_bytes(),
        {"content-type": "application/json; charset=utf-8"},
    )


@pytest.fixture
def transport() -> MockTransport:
    return MockTransport([
        answer("/pokemon", "page_1"),
        answer("/pokemon/pikachu", "pokemon"),
        answer("/pokemon-species/25/", "species"),
        answer("/pokemon-species/pikachu", "species"),
        answer("/ability/static", "ability"),
        answer("/move/thunderbolt", "move"),
    ])


def test_nested_dataclasses_are_built(transport):
    api     = PokeAPI(transport=transport)
    pikachu = api.pokemon.retrieve("pikachu")
    assert pikachu.types[0].type.name == "electric"
    assert pikachu.abilities[1].is_hidden is True
    assert pikachu.sprites["front_default"].endswith("/25.png")
    assert api.abilities.retrieve("static").effect_entries[0].effect
    assert api.moves.retrieve("thunderbolt").power


def test_a_reference_resolves_to_its_entity(transport):
    api     = PokeAPI(transport=transport)
    pikachu = api.pokemon.retrieve("pikachu")
    species = api.resolve(pikachu.species, Species)
    assert species == api.species.retrieve("pikachu")
    assert species.evolves_from_species is not None


def test_pages_follow_the_body_link(transport):
    transport.script(answer("/pokemon", "page_1"), answer("/pokemon", "page_2"))
    pages = list(PokeAPI(transport=transport).pages(limit=2))
    names = [entry.name for page in pages for entry in page.results]
    assert names == ["bulbasaur", "ivysaur", "venusaur"]


def test_a_listing_that_loops_is_stopped(transport):
    with pytest.raises(PaginationError):
        list(PokeAPI(transport=transport).pages(limit=2))


def test_missing_and_malformed_entities(transport):
    transport.add(Route("GET", f"{V2}/move/none", 404, b"Not Found"))
    transport.add(Route.json("GET", f"{V2}/move/odd", {"id": 1}))
    api = PokeAPI(transport=transport)
    with pytest.raises(NotFoundError):
        api.moves.retrieve("none")
    with pytest.raises(ResponseValidationError):
        api.moves.retrieve("odd")


# ── One Response, Four Model Systems ─────────────────────────────────────────

class PydanticMove(pydantic.BaseModel):
    id:    int
    name:  str
    power: int | None = None


class StructMove(msgspec.Struct):
    id:    int
    name:  str
    power: int | None = None


@dataclass
class DataMove:
    id:    int
    name:  str
    power: int | None = None


class DictMove(TypedDict):
    id:    int
    name:  str
    power: int | None


class MixedMoves(Namespace[DataMove]):
    PATH = "/move"

    @operation(OpMethod.GET, "/{key}")
    def data(self, key: str) -> DataMove: ...

    @operation(OpMethod.GET, "/{key}")
    def pydantic(self, key: str) -> PydanticMove: ...

    @operation(OpMethod.GET, "/{key}")
    def struct(self, key: str) -> StructMove: ...

    @operation(OpMethod.GET, "/{key}")
    def typed(self, key: str) -> DictMove: ...


class MixedAPI(Client):
    HOST    = PokeAPI.HOST
    ADAPTER = AdapterRegistry

    @namespace()
    def moves(self) -> MixedMoves: ...


def test_one_client_mixes_model_libraries(transport):
    moves = MixedAPI(transport=transport).moves
    built = [
        moves.data("thunderbolt"),
        moves.pydantic("thunderbolt"),
        moves.struct("thunderbolt"),
    ]
    assert [type(move) for move in built] == [DataMove, PydanticMove, StructMove]
    assert len({(move.id, move.name, move.power) for move in built}) == 1
    assert moves.typed("thunderbolt")["id"] == built[0].id
