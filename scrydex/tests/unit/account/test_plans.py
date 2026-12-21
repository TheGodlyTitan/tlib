"""The plan, and what knowing it buys.

The SDK could never tell a card the API *would not* serve population
reports for from a card that simply has none: both arrive without any.
The usage endpoint settles it for free -- the account's monthly
allowance names the plan, and the plan says which of the two happened.

These are the two halves. A feature the plan does not reach is refused
before the request is sent, so the credit is not spent finding out; a
feature it does reach is served, empty or not, and never mistaken for a
refusal.

There is no third half. A client with no plan does not run -- it is read
at startup or nothing is served -- which is core/test_client.py's subject.

Offline throughout: the plan is handed to the fake client rather than
read, and `tests/unit/conftest.py` blocks the socket either way.
"""
from __future__ import annotations
import asyncio

import pytest

from scrydex.errors import PlanAccessError
from scrydex.account import (
    AccountUsage,
    Feature,
    Plan,
)
from scrydex.storage import ScrydexStorage

from support.cases import (
    without_includes,
    with_includes,
    CASES,
    USAGE,
    Wired,
)


POKEMON = CASES[0]


@pytest.fixture
def wired(request, db_path):
    """A Pokemon namespace on a throwaway store, on the plan asked for."""
    plan    = getattr(request, "param", Plan.GROWTH)
    storage = ScrydexStorage(db_path)
    yield Wired(POKEMON, storage, plan=plan)
    asyncio.run(storage.close())


def on(plan):
    """Mark the `wired` fixture with the plan the account is on."""
    return pytest.mark.parametrize("wired", [plan], indirect=True)


# The allowance names the plan


@pytest.mark.parametrize(
    ("credits", "plan"),
    [
        (5_000,     Plan.STARTER),
        (50_000,    Plan.GROWTH),
        (250_000,   Plan.PROFESSIONAL),
        (1_000_000, Plan.ENTERPRISE),
        # Enterprise is a negotiated floor, not a figure.
        (4_000_000, Plan.ENTERPRISE),
    ],
)
def test_an_allowance_names_its_plan(credits, plan):
    """Map known credit allowances and the Enterprise floor to their tiers."""
    assert Plan.from_credits(credits) is plan


def test_an_unrecognised_allowance_names_no_plan():
    """Leave unrecognised allowances without a plan."""
    # Nearest-match would refuse calls the account can make, so an
    # allowance that fits no tier leaves the plan unknown instead.
    assert Plan.from_credits(7_500) is None
    assert Plan.from_credits(0) is None


def test_the_recorded_reading_derives_the_starter_plan():
    """Derive Starter from recorded usage and verify the daily credits."""
    usage = AccountUsage.model_validate(USAGE)
    assert usage.monthly_credits == 5_000
    assert usage.plan is Plan.STARTER
    assert usage.daily_usage[2].credits_consumed == 6


def test_overage_credits_come_off_the_allowance():
    """Exclude overage credits when deriving the monthly allowance."""
    # Overage is spent past the allowance, so counting it as consumed
    # would read a Starter account 200 credits over as a 5,200 plan.
    usage = AccountUsage.model_validate(
        {
            **USAGE,
            "total_credits_consumed": 5_200,
            "overage_credits_consumed": 200,
            "credits_remaining": 0,
        },
    )
    assert usage.monthly_credits == 5_000
    assert usage.plan is Plan.STARTER


def test_only_starter_is_short():
    """Give Starter raw prices alone and higher tiers every feature."""
    assert Plan.STARTER.features == {Feature.RAW_PRICES}
    for plan in (Plan.GROWTH, Plan.PROFESSIONAL, Plan.ENTERPRISE):
        assert plan.features == frozenset(Feature)
    assert Feature.POP_REPORTS.required_plan is Plan.GROWTH
    assert Feature.RAW_PRICES.required_plan is Plan.STARTER


# A locked feature is refused before the credit is spent


@on(Plan.STARTER)
@pytest.mark.parametrize(
    "asked",
    [{"pop_reports": True}, {"graded_prices": True}],
)
async def test_a_locked_feature_is_refused_without_sending_anything(wired, asked):
    """Report gated features and the current tier before sending a request."""
    wired.http.bodies[wired.card_path] = without_includes(wired.card)

    with pytest.raises(PlanAccessError) as raised:
        await wired.cards_resource.fetch(wired.card_id, **asked)

    assert raised.value.plan is Plan.STARTER
    assert raised.value.features == tuple(asked)
    # The whole point of gating locally: nothing was sent, so nothing
    # was billed to find out what the plan already said.
    assert wired.paths == []


@on(Plan.STARTER)
async def test_a_locked_walk_is_refused_before_its_first_page(wired):
    """Refuse a gated collection walk before requesting the first page."""
    walk = wired.cards_resource.get_all(limit=None, pop_reports=True)
    with pytest.raises(PlanAccessError):
        await _walk(walk)
    assert wired.paths == []


@on(Plan.STARTER)
async def test_a_feature_the_plan_does_reach_is_not_refused(wired):
    """Fetch raw prices on Starter."""
    # Raw prices are on every plan, so asking for them on Starter is an
    # ordinary request.
    wired.http.bodies[wired.card_path] = with_includes(wired.card)
    card = await wired.cards_resource.fetch(
        wired.card_id,
        raw_prices=True,
    )
    assert card.variants[0].prices
    assert wired.paths == [wired.card_path]


# A card with nothing to report is not a refusal


@on(Plan.GROWTH)
async def test_a_card_nobody_graded_is_served_rather_than_refused(wired):
    """Serve an ungraded card with an empty population report on Growth."""
    # The models treat absent and empty population reports alike.
    wired.http.bodies[wired.card_path] = with_includes(wired.card)

    card = await wired.cards_resource.fetch(
        wired.card_id,
        pop_reports=True,
    )
    assert card.id == wired.card_id
    assert card.variants[0].pop_reports == []


@on(Plan.GROWTH)
async def test_the_plan_outranks_the_payload(wired):
    """Serve a card without a population report when the plan allows it."""
    # Even a body with the key missing altogether does not raise once the
    # plan has said the feature is reachable. The plan is the authority,
    # and the payload is not consulted at all.
    wired.http.bodies[wired.card_path] = without_includes(wired.card)
    assert (
        await wired.cards_resource.fetch(wired.card_id, pop_reports=True)
    ).id == wired.card_id


# Raw and graded prices are asked for apart


async def test_raw_and_graded_prices_are_separate_storage_reads(wired):
    """Filter cached cards by the presence of the requested price type."""
    # Both arrive under the one `include`, and a card may carry raw
    # prices and no graded ones on any plan -- so a caller who needs
    # graded ones is not answered by a row holding only raw.
    raw_only = with_includes(wired.card)
    for variant in raw_only["variants"]:
        variant["prices"] = [p for p in variant["prices"] if p["type"] == "raw"]
    wired.http.bodies[wired.card_path] = raw_only

    await wired.cards_resource.fetch(wired.card_id)

    assert await wired.repository.get_card(
        wired.card_id,
        raw_prices=True,
    ) is not None
    assert await wired.repository.get_card(
        wired.card_id,
        graded_prices=True,
    ) is None
    assert await wired.repository.count_cards(raw_prices=True) == 1
    assert await wired.repository.count_cards(graded_prices=True) == 0


async def _walk(cards) -> list[str]:
    """Collect card IDs from an asynchronous walk."""
    return [card.id async for card in cards]
