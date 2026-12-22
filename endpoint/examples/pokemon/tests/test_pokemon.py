"""Covers the PokéAPI example."""
from __future__ import annotations
from pathlib import Path

import pytest

from endpoint import (
    ResponseValidationError,
    PaginationError,
    NotFoundError,
    MemoryCache,
)
from endpoint.testing import MockTransport, Route
from pokemon import PokeAPI, Pokemon, Species


FIXTURES = Path(__file__).parent / "fixtures"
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
    species = api.resolve(pikachu.species)
    assert isinstance(species, Species)
    assert species == api.species.retrieve("pikachu")
    assert species.evolves_from_species is not None


def test_a_listed_reference_resolves_to_its_collections_entity(transport):
    api = PokeAPI(transport=transport)
    transport.add(answer("/pokemon/1/", "pokemon"))
    first = next(api.pokemon.list.items(limit=2))
    assert isinstance(api.resolve(first), Pokemon)


def test_a_reference_to_an_entity_with_no_model_gives_plain_data(transport):
    api     = PokeAPI(transport=transport)
    pikachu = api.pokemon.retrieve("pikachu")
    transport.add(Route.json("GET", f"{V2}/type/13/", {"id": 13}))
    assert api.resolve(pikachu.types[0].type) == {"id": 13}


def test_pages_follow_the_body_link(transport):
    transport.script(answer("/pokemon", "page_1"), answer("/pokemon", "page_2"))
    pages = list(PokeAPI(transport=transport).pokemon.list.pages(limit=2))
    names = [entry.name for page in pages for entry in page.items]
    assert names == ["bulbasaur", "ivysaur", "venusaur"]


@pytest.mark.parametrize("name, path", [
    ("pokemon", "/pokemon"), ("species", "/pokemon-species"),
    ("abilities", "/ability"), ("moves", "/move"),
])
def test_every_collection_lists_references(name, path):
    transport = MockTransport([
        Route.json("GET", f"{V2}{path}", {
            "count": 1, "next": None, "previous": None,
            "results": [{"name": "x", "url": f"https://pokeapi.co{V2}{path}/1/"}],
        }),
    ])
    collection = getattr(PokeAPI(transport=transport), name)
    [page] = collection.list.pages(limit=5)
    assert page.results[0].name == "x"
    assert transport.last.path == f"{V2}{path}"


def test_a_move_may_have_no_pp(transport):
    transport.add(answer("/move/10001", "move_without_pp"))
    move = PokeAPI(transport=transport).moves.retrieve(10001)
    assert (move.name, move.pp, move.power) == ("shadow-rush", None, 55)


def test_a_repeated_read_is_revalidated():
    fixture   = answer("/move/thunderbolt", "move")
    transport = MockTransport()
    transport.script(
        Route("GET", fixture.path, 200, fixture.content,
              {**fixture.headers, "etag": 'W/"1"'}),
        Route("GET", fixture.path, 304),
    )
    api = PokeAPI(transport=transport, cache=MemoryCache())
    assert api.moves.retrieve("thunderbolt") == api.moves.retrieve("thunderbolt")
    assert transport.last.headers["If-None-Match"] == 'W/"1"'


def test_a_listing_that_loops_is_stopped(transport):
    with pytest.raises(PaginationError):
        list(PokeAPI(transport=transport).pokemon.list.pages(limit=2))


def test_missing_and_malformed_entities(transport):
    transport.add(Route("GET", f"{V2}/move/none", 404, b"Not Found"))
    transport.add(Route.json("GET", f"{V2}/move/odd", {"id": 1}))
    api = PokeAPI(transport=transport)
    with pytest.raises(NotFoundError):
        api.moves.retrieve("none")
    with pytest.raises(ResponseValidationError):
        api.moves.retrieve("odd")
