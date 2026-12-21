from __future__ import annotations
from typing import TYPE_CHECKING
from random import Random

import pytest

from lib.enums import Currency

from api.draw import (
    RewardResolver,
    BonusContext,
)
from api.draw.rules import RewardsConfig

if TYPE_CHECKING:
    from api.content import Catalog


# `RewardResolver` is pure — config in, outcome out, no session — so this
# suite needs no database beyond the catalog the prints come from. That is
# the point of having split it out of the service: reward maths is the most
# logic-dense part of a draw and now the cheapest part to pin.


# ── Helpers ───────────────────────────────────────────────────────────────────

def rewards(**overrides) -> RewardsConfig:
    """
    Build a `RewardsConfig` from a partial description.

    Every section defaults to empty, so a test states only the mechanism it
    is exercising.
    """
    return RewardsConfig.model_validate({
        "rarity_rewards":      overrides.get("rarity_rewards", {}),
        "variant_multipliers": overrides.get("variant_multipliers", []),
        "variant_rewards":     overrides.get("variant_rewards", []),
        "bonus_rewards":       overrides.get("bonus_rewards", {}),
    })


def context(
    *,
    owned:    int = 1,
    total:    int = 1,
    first_today: bool = False,
) -> BonusContext:
    """A `BonusContext` with the facts a test cares about."""
    return BonusContext(
        owned_count    = owned,
        total_draws    = total,
        is_first_today = first_today,
    )


@pytest.fixture
def common(store: Catalog):
    """The catalog's common print — `tcg_common`, primary, no variant."""
    return store.print("core-1")


@pytest.fixture
def holofoil(store: Catalog):
    """The catalog's Holofoil variant of a `tcg_rare_holo` card."""
    return store.print("holo-4a")


# ── Base Reward ───────────────────────────────────────────────────────────────

def test_a_rarity_entry_pays_its_xp_and_currency(common) -> None:
    resolver = RewardResolver(rewards(rarity_rewards={
        "tcg_common": {"xp": 3, "currencies": {"coin": 7}},
    }))

    outcome = resolver.resolve(common, context())

    assert outcome.xp == 3
    assert outcome.earnings == {Currency.COIN: 7}


def test_an_unlisted_rarity_pays_nothing(common) -> None:
    resolver = RewardResolver(rewards(rarity_rewards={
        "tcg_rare_holo": {"xp": 99, "currencies": {"coin": 99}},
    }))

    outcome = resolver.resolve(common, context())

    assert outcome.is_empty is True


def test_a_range_is_rolled_within_its_bounds(common) -> None:
    resolver = RewardResolver(
        rewards(rarity_rewards={
            "tcg_common": {"xp": [5, 10], "currencies": {"coin": [1, 3]}},
        }),
        rng = Random(1),
    )

    outcome = resolver.resolve(common, context())

    assert 5 <= outcome.xp <= 10
    assert 1 <= outcome.earnings[Currency.COIN] <= 3


def test_the_same_seed_pays_the_same_amount(common) -> None:
    config = rewards(rarity_rewards={
        "tcg_common": {"xp": [1, 100], "currencies": {"coin": [1, 100]}},
    })

    first  = RewardResolver(config, rng=Random(42)).resolve(common, context())
    second = RewardResolver(config, rng=Random(42)).resolve(common, context())

    assert (first.xp, first.earnings) == (second.xp, second.earnings)


# ── Variants ──────────────────────────────────────────────────────────────────

def test_a_variant_multiplier_scales_the_base(holofoil) -> None:
    resolver = RewardResolver(rewards(
        rarity_rewards={"tcg_rare_holo": {"xp": 10, "currencies": {"coin": 20}}},
        variant_multipliers=[{"name": "Holofoil", "mult": 2.5}],
    ))

    outcome = resolver.resolve(holofoil, context())

    assert outcome.xp == 25
    assert outcome.earnings[Currency.COIN] == 50


def test_an_unlisted_variant_multiplies_by_one(holofoil) -> None:
    resolver = RewardResolver(rewards(
        rarity_rewards={"tcg_rare_holo": {"xp": 10, "currencies": {}}},
        variant_multipliers=[{"name": "Reverse Holo", "mult": 9.0}],
    ))

    outcome = resolver.resolve(holofoil, context())

    assert outcome.xp == 10


def test_a_primary_print_is_never_multiplied(common) -> None:
    # `variant` is None for a primary print, which must not match a
    # variant's multiplier.
    resolver = RewardResolver(rewards(
        rarity_rewards={"tcg_common": {"xp": 4, "currencies": {}}},
        variant_multipliers=[{"name": "Holofoil", "mult": 5.0}],
    ))

    outcome = resolver.resolve(common, context())

    assert outcome.xp == 4


def test_a_variant_reward_is_added_after_the_multiplier(holofoil) -> None:
    # The flat reward is for the variant, so multiplying it by the variant's
    # own multiplier would compound the same idea twice.
    resolver = RewardResolver(rewards(
        rarity_rewards={"tcg_rare_holo": {"xp": 0, "currencies": {"coin": 10}}},
        variant_multipliers=[{"name": "Holofoil", "mult": 2.0}],
        variant_rewards=[{"name": "Holofoil", "currencies": {"coin": 5}}],
    ))

    outcome = resolver.resolve(holofoil, context())

    assert outcome.earnings[Currency.COIN] == 25  # (10 * 2) + 5


def test_a_variant_reward_pays_even_with_no_rarity_entry(holofoil) -> None:
    # Granted for pulling the variant, not for the rarity — so an unlisted
    # rarity does not suppress it.
    resolver = RewardResolver(rewards(
        variant_rewards=[{"name": "Holofoil", "currencies": {"shinedust": 5}}],
    ))

    outcome = resolver.resolve(holofoil, context())

    assert outcome.earnings == {Currency.SHINEDUST: 5}


# ── Bonuses ───────────────────────────────────────────────────────────────────

def test_the_new_card_bonus_fires_on_a_first_copy(common) -> None:
    resolver = RewardResolver(rewards(
        bonus_rewards={"new_card": {"xp": 50, "currencies": {"coin": 5}}},
    ))

    outcome = resolver.resolve(common, context(owned=1))

    assert outcome.bonuses == ("new_card",)
    assert outcome.xp == 50
    assert outcome.earnings[Currency.COIN] == 5


def test_the_new_card_bonus_does_not_fire_on_a_duplicate(common) -> None:
    resolver = RewardResolver(rewards(
        bonus_rewards={"new_card": {"xp": 50, "currencies": {}}},
    ))

    outcome = resolver.resolve(common, context(owned=2))

    assert outcome.bonuses == ()


def test_the_daily_bonus_fires_on_the_first_draw_of_the_day(common) -> None:
    resolver = RewardResolver(rewards(
        bonus_rewards={"daily_draw": {"xp": 25, "currencies": {}}},
    ))

    outcome = resolver.resolve(common, context(first_today=True))

    assert outcome.bonuses == ("daily_draw",)


def test_the_daily_bonus_does_not_fire_otherwise(common) -> None:
    resolver = RewardResolver(rewards(
        bonus_rewards={"daily_draw": {"xp": 25, "currencies": {}}},
    ))

    outcome = resolver.resolve(common, context(first_today=False))

    assert outcome.bonuses == ()


@pytest.mark.parametrize(
    ("total", "fires"),
    [(1, False), (2, False), (3, True), (6, True), (7, False)],
)
def test_the_draw_count_bonus_fires_every_nth_draw(
    common,
    total: int,
    fires: bool,
) -> None:
    resolver = RewardResolver(rewards(
        bonus_rewards={"draw_count": {"every": 3, "xp": 10, "currencies": {}}},
    ))

    outcome = resolver.resolve(common, context(total=total))

    assert ("draw_count" in outcome.bonuses) is fires


def test_the_draw_count_bonus_does_not_fire_at_zero_draws(common) -> None:
    # `0 % every == 0`, so without the positive-count guard a player's very
    # first draw would pay the milestone.
    resolver = RewardResolver(rewards(
        bonus_rewards={"draw_count": {"every": 100, "xp": 10, "currencies": {}}},
    ))

    outcome = resolver.resolve(common, context(total=0))

    assert outcome.bonuses == ()


def test_the_lucky_bonus_fires_at_certainty(common) -> None:
    resolver = RewardResolver(
        rewards(bonus_rewards={
            "lucky_draw": {"chance": 1.0, "xp": 500, "currencies": {}}
        }),
        rng = Random(1),
    )

    outcome = resolver.resolve(common, context())

    assert outcome.bonuses == ("lucky_draw",)


def test_the_lucky_bonus_is_chance_gated(common) -> None:
    # A seeded rng makes a probabilistic trigger assertable rather than
    # flaky: this seed's first `random()` is above 0.001.
    resolver = RewardResolver(
        rewards(bonus_rewards={
            "lucky_draw": {"chance": 0.001, "xp": 500, "currencies": {}}
        }),
        rng = Random(1),
    )

    outcome = resolver.resolve(common, context())

    assert outcome.bonuses == ()


def test_an_unconfigured_bonus_never_fires(common) -> None:
    resolver = RewardResolver(rewards())

    outcome = resolver.resolve(common, context(owned=1, total=100, first_today=True))

    assert outcome.bonuses == ()


# ── Stacking ──────────────────────────────────────────────────────────────────

def test_bonuses_stack_on_the_base_and_on_each_other(common) -> None:
    resolver = RewardResolver(rewards(
        rarity_rewards={"tcg_common": {"xp": 1, "currencies": {"coin": 1}}},
        bonus_rewards={
            "new_card":   {"xp": 10, "currencies": {"coin": 10}},
            "daily_draw": {"xp": 100, "currencies": {"coin": 100}},
        },
    ))

    outcome = resolver.resolve(common, context(owned=1, first_today=True))

    assert outcome.xp == 111
    assert outcome.earnings[Currency.COIN] == 111


def test_bonuses_are_reported_in_a_fixed_order(common) -> None:
    # Fixed by `BONUS_ORDER` rather than by the config model's field order,
    # so adding a field cannot silently reorder an existing payout.
    resolver = RewardResolver(rewards(bonus_rewards={
        "lucky_draw": {"chance": 1.0, "xp": 1, "currencies": {}},
        "new_card":   {"xp": 1, "currencies": {}},
        "daily_draw": {"xp": 1, "currencies": {}},
    }))

    outcome = resolver.resolve(common, context(owned=1, first_today=True))

    assert outcome.bonuses == ("new_card", "daily_draw", "lucky_draw")


def test_a_bonus_currency_merges_with_the_base(common) -> None:
    resolver = RewardResolver(rewards(
        rarity_rewards={"tcg_common": {"xp": 0, "currencies": {"coin": 2}}},
        bonus_rewards={"new_card": {"xp": 0, "currencies": {"coin": 3}}},
    ))

    outcome = resolver.resolve(common, context(owned=1))

    assert outcome.earnings == {Currency.COIN: 5}


# ── Outcome ───────────────────────────────────────────────────────────────────

def test_the_resolver_never_reports_balances(common) -> None:
    # It says what is owed; the caller credits and fills these in.
    resolver = RewardResolver(rewards(
        rarity_rewards={"tcg_common": {"xp": 1, "currencies": {"coin": 1}}},
    ))

    outcome = resolver.resolve(common, context())

    assert outcome.new_balances == {}


def test_total_earned_sums_every_currency(common) -> None:
    resolver = RewardResolver(rewards(
        rarity_rewards={
            "tcg_common": {"xp": 0, "currencies": {"coin": 3, "gold": 4}}
        },
    ))

    outcome = resolver.resolve(common, context())

    assert outcome.total_earned == 7


def test_an_empty_outcome_reports_itself_empty(common) -> None:
    outcome = RewardResolver(rewards()).resolve(common, context())

    assert outcome.is_empty is True
    assert outcome.total_earned == 0


# ── Context ───────────────────────────────────────────────────────────────────

@pytest.mark.parametrize(("owned", "expected"), [(0, True), (1, True), (2, False)])
def test_is_new_card_covers_a_first_copy(owned: int, expected: bool) -> None:
    # Zero as well as one: a caller reading the count before the issue would
    # pass 0, and that is still a new card.
    assert context(owned=owned).is_new_card is expected
