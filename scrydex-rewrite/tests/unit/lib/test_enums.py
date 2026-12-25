"""An enum value the SDK does not know costs a log line, not the response.

Offline. The payload is the recorded card from ``payloads/``, mutated per
test. Sentinel values are unique per test because the log is deduplicated
per distinct value for the life of the process -- and, since such a value
is now interned as a member of its enum, because an enum's member table
is process-wide state these tests would otherwise share.
"""
from __future__ import annotations
from copy import deepcopy
import logging

import pytest

from scrydex.errors import ModelValidationError
from scrydex.lib.enums import ScrydexEnum
from scrydex.riftbound import RiftboundCard
from scrydex.one_piece import OnePieceCard
from scrydex.lorcana import LorcanaCard
from scrydex.gundam import GundamCard
from scrydex.mtg import MTGCard
from scrydex.pokemon import (
    PokemonCardVariant,
    PokemonCard,
    Subtype,
    Variant,
)
from scrydex.utils import validate_model

from support.payloads import (
    payload,
    stamped,
)


# Stamped, as `ScrydexResponse.stamp` hands a record to a model: the
# models declare `fetched_at` with no default, so an unstamped payload
# is not a payload any of them accept.
CARD = stamped(payload("card"))


def test_an_unknown_enum_value_becomes_a_member_and_is_logged(caplog):
    """Keep a new variant as an unknown member and log its field."""
    payload = deepcopy(CARD)
    payload["variants"][0]["name"] = "gamestopStamp_a"

    with caplog.at_level(logging.WARNING, logger="scrydex.lib.enums"):
        card = PokemonCard.model_validate(payload)

    name = card.variants[0].name

    # The field is annotated `Variant` and holds one whichever value arrived,
    # so whatever a caller reaches for after `==` answers and does not raise.
    assert name == "gamestopStamp_a"
    assert isinstance(name, Variant)
    assert name.value == "gamestopStamp_a"
    assert name.name == "gamestopStamp_a"
    assert name.unknown

    message = caplog.text
    # `PokemonCardVariant` is the shared `CardVariant` scoped to this
    # game, so the class the log names is the subscription.
    assert f"{PokemonCardVariant.__name__}.name" in message
    assert "Variant" in message
    assert "gamestopStamp_a" in message


def test_an_unknown_member_stays_out_of_the_catalogue():
    """Exclude unknown variants from iteration and named members."""
    payload = deepcopy(CARD)
    payload["variants"][0]["name"] = "gamestopStamp_d"

    name = PokemonCard.model_validate(payload).variants[0].name

    # Iteration enumerates the catalogue even after an unknown value
    # is interned.
    assert name not in list(Variant)
    assert "gamestopStamp_d" not in Variant.__members__


def test_the_same_unknown_value_is_one_member():
    """Reuse one member instance for repeated unknown values."""
    payload = deepcopy(CARD)
    payload["variants"][0]["name"] = "gamestopStamp_e"

    first  = PokemonCard.model_validate(deepcopy(payload)).variants[0].name
    second = PokemonCard.model_validate(deepcopy(payload)).variants[0].name

    # Interned, so a sweep of 48,186 cards carrying one uncatalogued
    # rarity grows the member table by one and not by 48,186.
    assert first is second


def test_a_catalogued_member_is_not_unknown():
    """Identify catalogued variants and subtypes as known."""
    assert not Variant.HOLOFOIL.unknown
    assert not Subtype.STAGE_2.unknown


def test_an_unknown_value_spelling_a_member_name_is_still_unknown():
    """Keep a value that matches only a member name unknown."""
    # `unknown` is checked by identity rather than by name, because the
    # API could send `"HOLOFOIL"` where the member of that name holds
    # `"holofoil"`. Checked by name, such a value would claim to be
    # catalogued. Driven against a throwaway enum rather than `Variant`,
    # because interning a pseudo-member is process-wide state and a real
    # enum's would outlive this test.
    class Spelling(ScrydexEnum):
        """An enum with distinct member name and value spellings."""

        HOLOFOIL = "holofoil"

    admitted = Spelling("HOLOFOIL")

    assert admitted.unknown
    assert admitted is not Spelling.HOLOFOIL
    assert not Spelling.HOLOFOIL.unknown


def test_past_the_bound_the_raw_string_is_kept(monkeypatch):
    """Keep a raw string when the unknown member limit is reached."""
    from scrydex.lib import enums

    # The pathological case: a broken API sending a fresh value per
    # record. The enum stops growing and the value degrades to the raw
    # `str` the SDK kept before 008, rather than raising.
    monkeypatch.setattr(enums, "PSEUDO_LIMIT", 0)

    payload = deepcopy(CARD)
    payload["variants"][0]["name"] = "gamestopStamp_f"

    name = PokemonCard.model_validate(payload).variants[0].name

    assert name == "gamestopStamp_f"
    assert not isinstance(name, Variant)
    assert "gamestopStamp_f" not in Variant._value2member_map_


def test_a_known_enum_value_is_still_a_member():
    """Return catalogued variant and subtype members by identity."""
    card = PokemonCard.model_validate(deepcopy(CARD))

    assert card.variants[0].name is Variant.HOLOFOIL
    assert card.subtypes[0] is Subtype.STAGE_2


def test_one_unknown_member_does_not_degrade_the_rest_of_the_list():
    """Preserve known subtype members alongside unknown strings."""
    payload = deepcopy(CARD)
    payload["subtypes"] = ["Stage 2", "gamestopStamp_b"]

    card = PokemonCard.model_validate(payload)

    assert card.subtypes[0] is Subtype.STAGE_2
    assert card.subtypes[1] == "gamestopStamp_b"


def test_the_log_line_is_written_once_per_distinct_value(caplog):
    """Deduplicate warnings for repeated unknown variant values."""
    payload = deepcopy(CARD)
    payload["variants"][0]["name"] = "gamestopStamp_c"

    with caplog.at_level(logging.WARNING, logger="scrydex.lib.enums"):
        for _ in range(3):
            PokemonCard.model_validate(deepcopy(payload))

    assert len(caplog.records) == 1


def test_a_structural_failure_raises_the_sdk_exception():
    """Report the model, payload, and validation error for missing data."""
    payload = deepcopy(CARD)
    del payload["variants"][0]["prices"]

    with pytest.raises(ModelValidationError) as exc_info:
        validate_model(PokemonCard, payload)

    exc = exc_info.value
    assert exc.model is PokemonCard
    assert exc.raw_data is payload
    assert exc.validation_error.error_count() == 1
    assert "PokemonCard" in str(exc)


def test_a_value_that_is_not_a_string_is_not_tolerated():
    """Raise a model validation error for an object in a variant field."""
    payload = deepcopy(CARD)
    payload["variants"][0]["name"] = {"name": "holofoil"}

    with pytest.raises(ModelValidationError):
        validate_model(PokemonCard, payload)


def test_a_valid_payload_passes_through_the_helper():
    """Return a validated card with the supplied ID."""
    assert validate_model(PokemonCard, deepcopy(CARD)).id == CARD["id"]


# Every game's rarity
#
# `ScrydexEnum` is one base class, but a member table is per enum, so
# the tolerance above is asserted once per game rather than once: the
# two tests below are the Pokemon pair, parametrised over the six
# `Rarity` enums, so a seventh game is a row.

GAMES = (
    (PokemonCard,   "card"),
    (MTGCard,       "mtg/card"),
    (GundamCard,    "gundam/card"),
    (OnePieceCard,  "one_piece/card"),
    (LorcanaCard,   "lorcana/card"),
    (RiftboundCard, "riftbound/card"),
)

every_tcg = pytest.mark.parametrize(
    ("card_model", "recorded"), GAMES, ids=[name for _, name in GAMES],
)


@every_tcg
def test_an_unknown_rarity_becomes_a_member_of_its_games_enum(card_model, recorded):
    """Preserve a new rarity as an unknown member of its game enum."""
    record   = stamped(payload(recorded))
    sentinel = f"gamestopRarity_g_{card_model.__name__}"

    # The recorded value first, for the enum class to compare against:
    # `rarity` is `Rarity | None` on three games and bare `Rarity` on
    # the other three, so the class is read off a value rather than off
    # the annotation.
    known  = card_model.model_validate(record).rarity
    rarity = card_model.model_validate(
        {**record, "rarity": sentinel},
    ).rarity

    assert type(known).__name__ == "Rarity"
    assert isinstance(rarity, type(known))
    assert rarity == sentinel
    assert rarity.value == sentinel
    assert rarity.name == sentinel
    assert rarity.unknown


@every_tcg
def test_an_unknown_rarity_stays_out_of_its_games_catalogue(card_model, recorded):
    """Exclude unknown rarities from iteration and named members."""
    record   = stamped(payload(recorded))
    sentinel = f"gamestopRarity_h_{card_model.__name__}"

    rarity = card_model.model_validate(
        {**record, "rarity": sentinel},
    ).rarity
    enum   = type(rarity)

    assert rarity not in list(enum)
    assert sentinel not in enum.__members__
