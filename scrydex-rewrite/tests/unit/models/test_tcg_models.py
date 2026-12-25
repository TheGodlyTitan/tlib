"""Every game's card and expansion models, against a real response.

One recorded payload per game from ``payloads/``, validated the way a
resource validates one: stamped with the moment its response was fetched,
expansion included. What is asserted is what a model is for -- that the
response fits, that the fields come back as the payload sent them, that a
response the SDK cannot parse raises the SDK's own error carrying the raw
data, and that an unknown enum value costs a log line rather than the
response.

Offline, and no client: nothing here needs a transport, a store or a key.
Pokemon's field-level cases -- ``additional_numbers``, ``evolves_from``,
the ja aliases -- have their own files.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING
import logging

import pytest

from scrydex.errors import ModelValidationError
from scrydex.lib import TrendPeriod
from scrydex.models import CardPrice
from scrydex.utils import validate_model

from scrydex.one_piece import (
    OnePieceExpansion,
    OnePieceCard,
)
from scrydex.riftbound import (
    RiftboundExpansion,
    RiftboundCard,
)
from scrydex.lorcana import (
    LorcanaExpansion,
    LorcanaCard,
)
from scrydex.pokemon import (
    PokemonExpansion,
    PokemonCard,
)
from scrydex.gundam import (
    GundamExpansion,
    GundamCard,
)
from scrydex.mtg import (
    MTGExpansion,
    MTGCard,
)

from support.cases import with_includes
from support.payloads import (
    FETCHED_AT,
    stamped,
    payload,
)
from support.prices import (
    WALK_GRADED_PRICE,
    WALK_RAW_PRICE,
)

if TYPE_CHECKING:
    from typing import Any


@dataclass(frozen=True)
class Case:
    name:            str
    card_model:      type[Any]
    expansion_model: type[Any]
    payload:         str

    @property
    def card(self) -> dict:
        """Return the recorded card plus the response timestamp."""
        return stamped(payload(self.payload))

    @property
    def expansion(self) -> dict:
        """Return the expansion embedded in the stamped card payload."""
        return self.card["expansion"]


CASES = [
    Case("pokemon",   PokemonCard,   PokemonExpansion,   "card"),
    Case("mtg",       MTGCard,       MTGExpansion,       "mtg/card"),
    Case("gundam",    GundamCard,    GundamExpansion,    "gundam/card"),
    Case("one_piece", OnePieceCard,  OnePieceExpansion,  "one_piece/card"),
    Case("lorcana",   LorcanaCard,   LorcanaExpansion,   "lorcana/card"),
    Case("riftbound", RiftboundCard, RiftboundExpansion, "riftbound/card"),
]

every_tcg = pytest.mark.parametrize(
    "case", CASES, ids=[c.name for c in CASES],
)


@every_tcg
def test_a_recorded_card_validates_into_its_model(case):
    """Parse the recorded card with its identity and collector number."""
    payload = case.card
    card    = validate_model(case.card_model, payload)

    assert isinstance(card, case.card_model)
    assert card.id == payload["id"]
    assert card.name == payload["name"]
    assert card.number == payload["number"]


@every_tcg
def test_a_card_carries_the_moment_its_response_was_fetched(case):
    """Keep the response timestamp on the validated card."""
    # `fetched_at` is the SDK's own field: a replayed body is as old as
    # the day it was paid for, not as old as the model built from it.
    card = validate_model(case.card_model, case.card)
    assert card.fetched_at.isoformat() == FETCHED_AT


@every_tcg
def test_an_expansion_carries_the_moment_its_response_was_fetched(case):
    """Keep the response timestamp on the included expansion."""
    expansion = validate_model(case.expansion_model, case.expansion)
    assert expansion.fetched_at.isoformat() == FETCHED_AT


@every_tcg
def test_the_expansion_a_card_carries_validates_into_its_model(case):
    """Parse the embedded expansion with its recorded identity."""
    payload   = case.expansion
    expansion = validate_model(case.expansion_model, payload)

    assert isinstance(expansion, case.expansion_model)
    assert expansion.id == payload["id"]
    assert expansion.name == payload["name"]


@every_tcg
def test_a_card_validates_the_same_way_twice(case):
    """Produce equal cards when validating a payload twice."""
    # Validation reads the payload; it does not consume or mutate it.
    payload = case.card
    first   = validate_model(case.card_model, payload)
    assert validate_model(case.card_model, payload) == first


@every_tcg
@pytest.mark.parametrize("field", ["id", "name", "number"])
def test_a_card_missing_a_required_field_raises_the_sdk_error(case, field):
    """Expose the missing field and original payload in the error."""
    payload = {
        key: value for key, value in case.card.items() if key != field
    }

    with pytest.raises(ModelValidationError) as raised:
        validate_model(case.card_model, payload)

    # The raw payload travels with the error, which is what makes a
    # response the models reject something the caller still owns.
    assert raised.value.raw_data == payload
    assert field in str(raised.value)


@every_tcg
def test_a_card_whose_shape_is_wrong_is_not_tolerated(case):
    """Reject a response whose images have the wrong shape."""
    payload = {**case.card, "images": "not a list of images"}

    with pytest.raises(ModelValidationError):
        validate_model(case.card_model, payload)


@every_tcg
def test_an_unknown_rarity_is_kept_raw_and_logged(case, caplog):
    """Retain the unknown rarity string and log the observed value."""
    # Unique per game: the warning is deduplicated per distinct value
    # for the life of the process.
    sentinel = f"Unheard Of Rarity ({case.name})"
    payload  = {**case.card, "rarity": sentinel}

    with caplog.at_level(logging.WARNING):
        card = validate_model(case.card_model, payload)

    assert card.rarity == sentinel
    assert any(
        sentinel in record.getMessage() for record in caplog.records
    )


@every_tcg
def test_a_known_rarity_is_still_a_member_of_the_enum(case):
    """Return a rarity enum member where the payload supplies one."""
    card   = validate_model(case.card_model, case.card)
    rarity = type(card).model_fields["rarity"].annotation

    if card.rarity is None:
        pytest.skip("the recorded card has no rarity")
    # `Rarity | None` on some games, bare `Rarity` on others; either
    # way the value the API sent is a member rather than a raw string.
    assert card.rarity.__class__.__name__ == "Rarity", rarity


# The priced card
#
# Four of the six recorded cards carry prices; the Pokemon and the MTG
# ones were captured by a plan holding no `include`, so they arrived
# with `prices: []` and no `pop_reports` at all. The priced shape is
# therefore built -- `with_includes` from `support/`, the same helper
# the retrieval suites walk -- and put through all six models, so the
# two unpriced games assert against the shape as well as the four
# that recorded it.


@every_tcg
def test_the_priced_shape_validates_into_its_model(case):
    """Validate each variant with one raw and one graded price."""
    card   = validate_model(case.card_model, with_includes(case.card))
    prices = [price for variant in card.variants for price in variant.prices]

    assert len(prices) == 2 * len(card.variants)
    assert all(isinstance(price, CardPrice) for price in prices)
    assert {price.type for price in prices} == {"raw", "graded"}


@every_tcg
def test_a_priced_card_keeps_the_figures_the_response_carried(case):
    """Keep the condition, grade, company and market figures."""
    card = validate_model(case.card_model, with_includes(case.card))
    raw, graded = card.variants[0].prices

    assert raw.condition == WALK_RAW_PRICE["condition"]
    assert raw.market == WALK_RAW_PRICE["market"]
    assert graded.grade == WALK_GRADED_PRICE["grade"]
    assert graded.company == WALK_GRADED_PRICE["company"]
    assert graded.market == WALK_GRADED_PRICE["market"]


@every_tcg
def test_a_priced_cards_trend_is_keyed_by_its_period(case):
    """Resolve trend period keys as enum members and keep the figures."""
    card   = validate_model(case.card_model, with_includes(case.card))
    trends = card.variants[0].prices[0].trends
    sent   = WALK_RAW_PRICE["trends"]

    # `dict[TrendPeriod, PriceTrend]`: the API's own `days_1` arrives as
    # a key and resolves to the member, which `==` alone would not show
    # -- a `dict[str, ...]` compares equal to it.
    assert list(trends) == [TrendPeriod(period) for period in sent]
    assert all(isinstance(period, TrendPeriod) for period in trends)
    assert (
        trends[TrendPeriod.ONE_DAY].price_change
        == sent["days_1"]["price_change"]
    )
