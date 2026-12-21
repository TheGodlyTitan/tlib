"""Pokemon field shapes: ``additional_numbers`` and ``evolves_from``.

``additional_numbers`` holds objects, not strings. ``evolves_from``
arrives as a bare string on Pokemon TCG Pocket cards.

Offline. The recorded card from ``payloads/``, mutated per test, and a
round trip through a temporary store.
"""
from __future__ import annotations
from copy import deepcopy
import asyncio

import pytest

from scrydex.pokemon import PokemonCard
from scrydex.storage import CardRepository, ScrydexStorage

from support.payloads import payload, stamped


# Stamped, as `ScrydexResponse.stamp` hands a record to a model: the
# models declare `fetched_at` with no default, so an unstamped payload
# is not a payload any of them accept.
CARD = stamped(payload("card"))
NUMBERS = [
    {
        "name": "30th Anniversary Pikachu Collection",
        "number": "1",
        "printed_number": "01/30",
    },
]


@pytest.fixture
def storage(db_path):
    store = ScrydexStorage(db_path)
    yield store
    asyncio.run(store.close())


@pytest.fixture
def repo(storage):
    return CardRepository(storage.connection, "scrydex_pokemon", PokemonCard)


def test_an_object_parses():
    payload = deepcopy(CARD)
    payload["additional_numbers"] = NUMBERS

    number = PokemonCard.model_validate(payload).additional_numbers[0]

    assert number.name == "30th Anniversary Pikachu Collection"
    assert number.number == "1"
    assert number.printed_number == "01/30"


async def test_a_round_trip_through_storage_keeps_every_field(storage, repo):
    payload = stamped(CARD, additional_numbers=NUMBERS)
    card    = PokemonCard.model_validate(payload)

    async with storage.transaction():
        await repo.upsert_card(payload)

    # The whole card, not just the numbers: the payload is stored as it
    # arrived, so there is nothing left for an assembly step to lose.
    assert await repo.get_card(card.id) == card


def test_a_bare_string_becomes_a_one_element_list():
    payload = deepcopy(CARD)
    payload["evolves_from"] = "Bulbasaur"

    assert PokemonCard.model_validate(payload).evolves_from == ["Bulbasaur"]


def test_a_list_is_left_alone():
    payload = deepcopy(CARD)
    payload["evolves_from"] = ["Bulbasaur"]

    assert PokemonCard.model_validate(payload).evolves_from == ["Bulbasaur"]
