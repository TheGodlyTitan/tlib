"""Every recorded payload validates into its model."""
from __future__ import annotations

import pytest

from scrydex.riftbound import RiftboundCard
from scrydex.one_piece import OnePieceProduct, OnePieceCard
from scrydex.account import AccountUsage
from scrydex.lorcana import LorcanaCard
from scrydex.gundam import GundamCard
from scrydex.mtg import MTGCard
from scrydex.pokemon import (
    PokemonExpansion,
    PokemonListing,
    PokemonProduct,
    PokemonCard,
)
from scrydex.utils import validate_model

from support.payloads import PAYLOADS, payload, stamped


MODELS = {
    "card":              PokemonCard,
    "expansion":         PokemonExpansion,
    "listing":           PokemonListing,
    "product":           PokemonProduct,
    "usage":             AccountUsage,
    "gundam/card":       GundamCard,
    "lorcana/card":      LorcanaCard,
    "mtg/card":          MTGCard,
    "one_piece/card":    OnePieceCard,
    "one_piece/product": OnePieceProduct,
    "riftbound/card":    RiftboundCard,
}


def test_every_recorded_payload_has_a_model():
    recorded = {
        path.relative_to(PAYLOADS).with_suffix("").as_posix()
        for path in PAYLOADS.rglob("*.json")
    }
    assert recorded == set(MODELS)


@pytest.mark.parametrize("name", MODELS)
def test_a_recorded_payload_validates(name):
    record = payload(name)
    if name != "usage":
        record = stamped(record)
    validate_model(MODELS[name], record)
