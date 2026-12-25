"""A list field the API sends as ``null`` arrives as an empty list.

Offline. The recorded cards from ``payloads/``, mutated per test. What is
asserted is that the caller never reads ``None`` out of a list field, and
that the field is still required -- omitting it is a response the model
rejects, where sending ``null`` is not.

Only the fields the models declared nullable are covered. A field declared
as a bare list stays required and non-null until a response says otherwise.
"""
from __future__ import annotations

from copy import deepcopy

import pytest

from scrydex.errors import ModelValidationError
from scrydex.utils import validate_model

from scrydex.pokemon import (
    PokemonCardTranslation,
    PokemonCard,
)
from scrydex.gundam import (
    GundamCardEffect,
    GundamCard,
)
from scrydex.riftbound import RiftboundCard

from support.payloads import (
    stamped,
    payload,
)


CASES = [
    (PokemonCard,   "card",           "subtypes"),
    (PokemonCard,   "card",           "evolves_from"),
    (GundamCard,    "gundam/card",    "rules"),
    (RiftboundCard, "riftbound/card", "domains"),
]

every_case = pytest.mark.parametrize(
    "model, payload, field",
    CASES,
    ids=[f"{model.__name__}.{field}" for model, _, field in CASES],
)


def _card(name: str) -> dict:
    return stamped(payload(name))


@every_case
def test_a_null_list_becomes_an_empty_list(model, payload, field):
    """Normalize explicit null on a nullable card field to an empty list."""
    raw = deepcopy(_card(payload))
    raw[field] = None

    assert getattr(validate_model(model, raw), field) == []


@every_case
def test_a_null_list_is_not_the_same_as_an_absent_one(model, payload, field):
    """Reject omission of a required nullable list."""
    raw = {
        key: value
        for key, value in _card(payload).items()
        if key != field
    }

    with pytest.raises(ModelValidationError):
        validate_model(model, raw)


@pytest.mark.parametrize("field", ["keywords", "timings"])
def test_a_null_list_on_a_nested_model(field):
    """Normalize null on a card effect list to an empty list."""
    # No recorded card carries an effect, so the payload is built here.
    effect = {"keywords": None, "timings": None, "text": "Destroy it."}

    assert getattr(GundamCardEffect.model_validate(effect), field) == []


@pytest.mark.parametrize(
    "field", ["subtypes", "types", "rules", "retreat_cost", "evolves_from"],
)
def test_a_null_list_on_a_translation(field):
    """Normalize null on a translation list to an empty list."""
    # No recorded card carries a translation either.
    translation = {
        "name": "フシギダネ",
        "supertype": "Pokémon",
        "subtypes": None,
        "types": None,
        "rules": None,
        "abilities": [],
        "attacks": [],
        "weaknesses": [],
        "resistances": [],
        "retreat_cost": None,
        "evolves_from": None,
        "flavor_text": None,
        "rarity": None,
        "expansion": {"name": "基本"},
    }

    assert getattr(
        PokemonCardTranslation.model_validate(translation), field,
    ) == []
