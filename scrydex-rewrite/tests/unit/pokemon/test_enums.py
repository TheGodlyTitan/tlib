"""A ja card's classification resolves to the same member as an en card's.

Offline. Every alias declared on a Pokemon enum must land on a real
member, and the observed ja values must not log.
"""
from __future__ import annotations
from copy import deepcopy
import logging

import pytest

from scrydex.pokemon import PokemonCard, EnergyType, Subtype, Supertype

from support.payloads import payload, stamped


# Stamped, as `ScrydexResponse.stamp` hands a record to a model: the
# models declare `fetched_at` with no default, so an unstamped payload
# is not a payload any of them accept.
CARD  = stamped(payload("card"))
ENUMS = (Supertype, Subtype, EnergyType)


@pytest.mark.parametrize("enum", ENUMS, ids=lambda e: e.__name__)
def test_every_alias_resolves_to_a_member(enum):
    for localised, canonical in enum.__aliases__.items():
        assert enum(localised) is enum(canonical)


def test_the_values_the_ja_sweep_logged_no_longer_log(caplog):
    payload = deepcopy(CARD)
    payload["supertype"] = "ポケモン"
    payload["subtypes"] = ["たね"]
    payload["types"] = ["草"]
    payload["retreat_cost"] = ["無"]
    payload["attacks"][0]["cost"] = ["草", "無"]
    payload["weaknesses"][0]["type"] = "炎"

    with caplog.at_level(logging.WARNING, logger="scrydex.lib.enums"):
        card = PokemonCard.model_validate(payload)

    assert card.supertype is Supertype.POKEMON
    assert card.subtypes == [Subtype.BASIC]
    assert card.types == [EnergyType.GRASS]
    assert card.retreat_cost == [EnergyType.COLORLESS]
    assert card.attacks[0].cost == [EnergyType.GRASS, EnergyType.COLORLESS]
    assert card.weaknesses[0].type is EnergyType.FIRE
    assert caplog.records == []


def test_an_unknown_value_is_still_kept_raw():
    payload = deepcopy(CARD)
    payload["supertype"] = "まだ知らない"

    assert PokemonCard.model_validate(payload).supertype == "まだ知らない"
