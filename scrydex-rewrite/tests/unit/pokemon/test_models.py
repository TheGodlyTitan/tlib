"""Pokemon field shapes: ``additional_numbers`` and ``evolves_from``.

``additional_numbers`` holds objects, not strings. ``evolves_from``
arrives as a bare string on Pokemon TCG Pocket cards.

Offline. The recorded card from ``payloads/``, mutated per test.
"""
from __future__ import annotations
from copy import deepcopy

from scrydex.pokemon import PokemonCard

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



def test_an_object_parses():
    payload = deepcopy(CARD)
    payload["additional_numbers"] = NUMBERS

    number = PokemonCard.model_validate(payload).additional_numbers[0]

    assert number.name == "30th Anniversary Pikachu Collection"
    assert number.number == "1"
    assert number.printed_number == "01/30"


def test_a_bare_string_becomes_a_one_element_list():
    payload = deepcopy(CARD)
    payload["evolves_from"] = "Bulbasaur"

    assert PokemonCard.model_validate(payload).evolves_from == ["Bulbasaur"]


def test_a_list_is_left_alone():
    payload = deepcopy(CARD)
    payload["evolves_from"] = ["Bulbasaur"]

    assert PokemonCard.model_validate(payload).evolves_from == ["Bulbasaur"]
