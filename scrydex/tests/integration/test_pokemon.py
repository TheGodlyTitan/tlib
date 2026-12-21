"""Live card validation and cache checks.

Unknown fields are ignored by the model and require a raw payload diff.

Notes
-----
``tests/README.md`` describes the payload refresh.
"""
from __future__ import annotations

import pytest

from scrydex.errors import NotFoundError
from scrydex.pokemon import PokemonCard

from support.payloads import (
    payload,
    stamped,
)


pytestmark = pytest.mark.asyncio(loop_scope="session")

CARD_ID = "me2-125"
"""The ID in ``tests/support/payloads/card.json``."""


@pytest.mark.credits(1)
async def test_the_recorded_card_still_arrives_and_still_validates(scrydex, ledger):
    """Check the recorded fields and serve the second read from cache."""
    before = ledger.requests

    card = await scrydex.pokemon.get_card(CARD_ID)

    assert isinstance(card, PokemonCard)
    assert card.id == CARD_ID
    assert ledger.requests == before + 1

    # Defaults can hide fields omitted from the live response.
    recorded = PokemonCard.model_validate(stamped(payload("card")))
    assert not recorded.model_fields_set - card.model_fields_set

    # The cache must be populated within this test, regardless of order.
    again = await scrydex.pokemon.get_card(CARD_ID)

    assert again.id == card.id
    assert ledger.requests == before + 1


@pytest.mark.credits(1)
async def test_a_card_the_api_has_no_record_of_raises_not_found(scrydex, ledger):
    """Check that a missing card raises `NotFoundError` without retries."""
    before = ledger.requests

    with pytest.raises(NotFoundError):
        await scrydex.pokemon.get_card("sdk-no-such-card")

    assert ledger.requests == before + 1
