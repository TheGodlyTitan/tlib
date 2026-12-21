from __future__ import annotations

import pytest

from lib.enums import PrintTier


# A tier is scored against an even share of the pool, not against the odds
# alone, so every case states a pool size as well: the same odds are a
# different tier in a pool of a different size.


@pytest.mark.parametrize(
    ("odds", "expected"),
    [
        (1.0,       PrintTier.TIER_1),
        (1 / 10,    PrintTier.TIER_1),
        (1 / 11,    PrintTier.TIER_2),
        (1 / 100,   PrintTier.TIER_2),
        (1 / 10**3, PrintTier.TIER_3),
        (1 / 10**4, PrintTier.TIER_4),
        (1 / 10**5, PrintTier.TIER_5),
        (1 / 10**6, PrintTier.TIER_6),
        (1 / 10**7, PrintTier.TIER_7),
        (1 / 10**8, PrintTier.TIER_8),
    ],
)
def test_each_decade_below_an_even_share_drops_one_tier(
    odds:     float,
    expected: PrintTier,
) -> None:
    # A one-print pool, so the odds are the score.
    assert PrintTier.of(odds, 1) is expected


def test_the_same_odds_tier_differently_in_differently_sized_pools() -> None:
    # One in a thousand is exactly an even share of a thousand prints, and
    # three decades of luck in a pool of one. The scoring is what keeps a
    # tier a property of the print rather than of the catalog's size.
    assert PrintTier.of(1 / 1_000, 1_000) is PrintTier.TIER_1
    assert PrintTier.of(1 / 1_000, 1) is PrintTier.TIER_3


def test_better_than_an_even_share_is_still_the_first_tier() -> None:
    # Scoring above 1.0 means the print is likelier than its poolmates,
    # which is the floor of the scale and not the unattainable tier.
    assert PrintTier.of(0.5, 10) is PrintTier.TIER_1


def test_longer_odds_than_the_last_tier_hold_at_the_floor() -> None:
    assert PrintTier.of(1 / 10**20, 1) is PrintTier.TIER_8


@pytest.mark.parametrize(
    ("odds", "pool_size"),
    [
        (0.0,  10),
        (-1.0, 10),
        (0.5,  0),
    ],
)
def test_nothing_to_score_is_the_unattainable_tier(
    odds:      float,
    pool_size: int,
) -> None:
    # Zero odds are what a promo and an admin grant both report, and a
    # print that was never rolled against odds has no luck to grade.
    assert PrintTier.of(odds, pool_size) is PrintTier.TIER_0
