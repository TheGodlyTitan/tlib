"""The plan an allowance names, and what each plan reaches.

The request-gating half of the current SDK's module arrives with the
fetching stages.
"""
from __future__ import annotations

import pytest

from scrydex.account import (
    AccountUsage,
    Feature,
    Plan,
)

from support.payloads import payload


USAGE = payload("usage")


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
