from __future__ import annotations
from typing import TYPE_CHECKING
from random import Random

from api.dailies import DailyRewardResolver
from lib.enums import Currency

from .conftest import (
    FIRST_MILESTONE_COIN,
    FIRST_MILESTONE_AT,
    LAST_MILESTONE_COIN,
    LAST_MILESTONE_AT,
    POOL_ID,
    BASE_COIN,
    TIER_COIN,
    BASE_XP,
    TIER_AT,
    build_config,
)

if TYPE_CHECKING:
    from typing import Any
    from api.dailies import (
        DailiesAPIConfig,
        ResolvedReward,
    )


# The resolver touches no session, so this module builds no database
# and no player. Every case is a config, a streak and a month count.


def resolve(
    config: DailiesAPIConfig,
    streak: int,
    month:  int,
) -> ResolvedReward:
    """
    Resolve one payout, seeded so a spread rolls the same way twice.

    Parameters
    ----------
    config : `DailiesAPIConfig`
        The figures to resolve against.
    streak : `int`
        The run length the claim reaches.
    month : `int`
        The month's claim count, including the claim.

    Returns
    -------
    `ResolvedReward`
        What the claim owes.
    """
    resolver = DailyRewardResolver(config, rng=Random(1))

    return resolver.resolve(streak=streak, month_claims=month)


# ── The Base Reward ───────────────────────────────────────────────────────────

def test_a_claim_under_every_threshold_pays_only_the_base_reward() -> None:
    owed = resolve(build_config(), streak=1, month=1)

    assert owed.xp        == BASE_XP
    assert owed.currency  == {Currency.COIN: BASE_COIN}
    assert owed.cards     == ()
    assert owed.milestone is None


def test_a_currency_that_rolls_nothing_is_absent_rather_than_zero() -> None:
    config = build_config(reward={
        "xp":       BASE_XP,
        "currency": {Currency.COIN: BASE_COIN, Currency.GOLD: 0},
    })

    owed = resolve(config, streak=1, month=1)

    assert owed.currency == {Currency.COIN: BASE_COIN}


# ── The Streak Ladder ─────────────────────────────────────────────────────────

def test_a_run_one_short_of_the_tier_does_not_reach_it() -> None:
    owed = resolve(build_config(), streak=TIER_AT - 1, month=1)

    assert owed.currency == {Currency.COIN: BASE_COIN}


def test_the_tier_stacks_on_the_base_reward_rather_than_replacing_it() -> None:
    owed = resolve(build_config(), streak=TIER_AT, month=1)

    assert owed.currency == {Currency.COIN: BASE_COIN + TIER_COIN}


def test_a_tier_keeps_paying_on_every_run_length_above_it() -> None:
    # The streak rewards not stopping, so the highest tier reached pays
    # again on every later claim rather than once on the claim that
    # reached it.
    for streak in (TIER_AT, TIER_AT + 1, TIER_AT + 100):
        owed = resolve(build_config(), streak=streak, month=1)

        assert owed.currency == {Currency.COIN: BASE_COIN + TIER_COIN}


def test_the_highest_reached_tier_is_the_one_that_pays() -> None:
    config = build_config(streaks={
        2:  {"currency": {Currency.COIN: 10}},
        5:  {"currency": {Currency.COIN: 20}},
        10: {"currency": {Currency.COIN: 40}},
    })

    owed = resolve(config, streak=7, month=1)

    assert owed.currency == {Currency.COIN: BASE_COIN + 20}


# ── The Milestone Ladder ──────────────────────────────────────────────────────

def test_a_milestone_fires_on_the_count_that_matches_it_exactly() -> None:
    owed = resolve(build_config(), streak=1, month=FIRST_MILESTONE_AT)

    assert owed.milestone == FIRST_MILESTONE_AT
    assert owed.currency  == {
        Currency.COIN: BASE_COIN + FIRST_MILESTONE_COIN,
    }


def test_a_count_past_a_milestone_does_not_fire_it_again() -> None:
    owed = resolve(build_config(), streak=1, month=FIRST_MILESTONE_AT + 1)

    assert owed.milestone is None
    assert owed.currency  == {Currency.COIN: BASE_COIN}


def test_each_milestone_is_reached_on_its_own_count() -> None:
    owed = resolve(build_config(), streak=1, month=LAST_MILESTONE_AT)

    assert owed.milestone == LAST_MILESTONE_AT
    assert owed.currency  == {
        Currency.COIN: BASE_COIN + LAST_MILESTONE_COIN,
    }


def test_a_tier_and_a_milestone_landing_together_both_pay() -> None:
    owed = resolve(build_config(), streak=TIER_AT, month=FIRST_MILESTONE_AT)

    expected = BASE_COIN + TIER_COIN + FIRST_MILESTONE_COIN

    assert owed.milestone == FIRST_MILESTONE_AT
    assert owed.currency  == {Currency.COIN: expected}


# ── Cards ─────────────────────────────────────────────────────────────────────

def test_a_card_block_is_carried_rather_than_rolled() -> None:
    # The resolver cannot see the pools, so it reports the block to
    # roll and leaves the rolling to the grant.
    config = build_config(milestones={
        FIRST_MILESTONE_AT: {"cards": {"pool": POOL_ID, "count": 3}},
    })

    owed = resolve(config, streak=1, month=FIRST_MILESTONE_AT)

    assert len(owed.cards)      == 1
    assert owed.cards[0].pool   == POOL_ID
    assert owed.cards[0].count  == 3


def test_every_reward_in_play_contributes_its_own_card_block() -> None:
    def cards(count: int) -> dict[str, Any]:
        return {"cards": {"pool": POOL_ID, "count": count}}

    config = build_config(
        reward     = cards(1),
        streaks    = {TIER_AT: cards(2)},
        milestones = {FIRST_MILESTONE_AT: cards(3)},
    )

    owed = resolve(config, streak=TIER_AT, month=FIRST_MILESTONE_AT)

    assert [block.count for block in owed.cards] == [1, 2, 3]


# ── Randomness ────────────────────────────────────────────────────────────────

def test_a_spread_rolls_inside_its_range() -> None:
    config = build_config(reward={
        "xp":       [20, 40],
        "currency": {Currency.COIN: [100, 250]},
    })

    owed = resolve(config, streak=1, month=1)

    assert 20  <= owed.xp                      <= 40
    assert 100 <= owed.currency[Currency.COIN] <= 250


def test_the_same_seed_rolls_the_same_payout_twice() -> None:
    # The injection the resolver exists for: a seeded `Random` is what
    # lets a figure be asserted rather than bounded.
    config = build_config(reward={
        "xp":       [20, 40],
        "currency": {Currency.COIN: [100, 250]},
    })

    first  = resolve(config, streak=1, month=1)
    second = resolve(config, streak=1, month=1)

    assert first == second


def test_two_seeds_roll_a_spread_differently() -> None:
    config = build_config(reward={"xp": [1, 1_000_000]})

    payouts = {
        DailyRewardResolver(config, rng=Random(seed)).resolve(
            streak       = 1,
            month_claims = 1,
        ).xp
        for seed in range(5)
    }

    assert len(payouts) > 1
