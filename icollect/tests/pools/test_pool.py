from __future__ import annotations
from collections import Counter
from random import Random

import pytest

from pools import EmptyPoolError, PrintPool


# `PrintPool` holds odds and nothing else, so none of this needs a catalog
# or a session — the odds are written out directly.


@pytest.fixture
def pool() -> PrintPool:
    """
    A pool of three drawable prints and one that can never come up.
    """
    return PrintPool(
        id = "sample",
        print_odds = {
            "a": 0.5,
            "b": 0.25,
            "zero": 0.0,
            "c": 0.25,
        },
    )


# ── Composition ───────────────────────────────────────────────────────────────

def test_print_count_counts_only_drawable_prints(pool: PrintPool) -> None:
    assert pool.print_count == 3


def test_total_count_counts_everything_held(pool: PrintPool) -> None:
    # The difference between the two is what `prune_zeros` controls.
    assert pool.total_count == 4


def test_total_odds_sums_drawable_odds(pool: PrintPool) -> None:
    assert pool.total_odds == pytest.approx(1.0)


def test_odds_of_reports_a_held_print(pool: PrintPool) -> None:
    assert pool.odds_of("b") == 0.25


def test_odds_of_an_absent_print_is_zero(pool: PrintPool) -> None:
    # A print that cannot be rolled and a print that is not here have the
    # same answer, and no caller should have to handle two.
    assert pool.odds_of("zero") == 0.0
    assert pool.odds_of("nothing") == 0.0


def test_a_held_print_is_in_the_pool(pool: PrintPool) -> None:
    assert "zero" in pool
    assert "nothing" not in pool


# ── Emptiness ─────────────────────────────────────────────────────────────────

def test_a_pool_with_prints_is_not_empty(pool: PrintPool) -> None:
    assert not pool.is_empty


def test_a_pool_holding_nothing_is_empty() -> None:
    assert PrintPool(id="none", print_odds={}).is_empty


def test_a_pool_of_only_zero_odds_prints_is_empty() -> None:
    # v1 reported this pool non-empty: it asked whether the mapping had
    # entries, not whether anything in it could be rolled. It passed the
    # build-time check, satisfied DrawService's fallback, and then raised
    # ValueError out of random.choices on the first draw.
    pool = PrintPool(id="dead", print_odds={"x": 0.0, "y": 0.0})

    assert pool.is_empty
    assert pool.print_count == 0
    assert pool.total_count == 2
    assert pool.total_odds == 0.0


# ── Rolling ───────────────────────────────────────────────────────────────────

def test_roll_returns_a_print_and_its_odds(pool: PrintPool) -> None:
    print_id, odds = pool.roll(Random(0))

    assert print_id in pool
    assert odds == pool.odds_of(print_id)


def test_roll_never_returns_a_zero_odds_print(pool: PrintPool) -> None:
    rng = Random(1)

    assert all(pool.roll(rng)[0] != "zero" for _ in range(500))


def test_roll_follows_the_odds(pool: PrintPool) -> None:
    rng = Random(20260926)

    drawn = Counter(pool.roll(rng)[0] for _ in range(20_000))

    # 0.5 / 0.25 / 0.25, within 2% of 20k rolls.
    assert drawn["a"] / 20_000 == pytest.approx(0.5, abs=0.02)
    assert drawn["b"] / 20_000 == pytest.approx(0.25, abs=0.02)
    assert drawn["c"] / 20_000 == pytest.approx(0.25, abs=0.02)


def test_roll_is_reproducible_from_a_seeded_source(pool: PrintPool) -> None:
    # v1 reached for the `random` module directly, so a test could only pin
    # a sequence down by patching the module out from under it.
    first  = [pool.roll(Random(42))[0] for _ in range(5)]
    second = [pool.roll(Random(42))[0] for _ in range(5)]

    assert first == second


def test_roll_defaults_to_the_shared_random_source(pool: PrintPool) -> None:
    # DrawService calls `pool.roll()` with no arguments; the rng parameter
    # must stay optional.
    assert pool.roll()[0] in pool


def test_rolling_an_empty_pool_raises(pool: PrintPool) -> None:
    empty = PrintPool(id="dead", print_odds={"x": 0.0})

    with pytest.raises(EmptyPoolError) as raised:
        empty.roll()

    assert raised.value.pool_id == "dead"


# ── Immutability ──────────────────────────────────────────────────────────────

def test_a_pool_cannot_be_reassigned(pool: PrintPool) -> None:
    with pytest.raises(AttributeError):
        pool.id = "other"  # type: ignore[misc]
