from __future__ import annotations
from typing import TYPE_CHECKING
import logging

import pytest

from lib.enums import CardRarity

from pools import (
    EmptyPoolError,
    PoolDefinition,
    PoolBuilder,
    WalkResult,
    PrintRate,
)

from .conftest import DRAWABLE_PRINTS, TOTAL_PRINTS

if TYPE_CHECKING:
    from pools import RateWalker


# `PoolBuilder` is a transform from a `WalkResult` to a `PrintPool`, so
# most of this needs no catalog at all — a result can be written out
# directly. v1's builder owned a `RateWalker` and could not be exercised
# without a whole cache behind it.


def rate(print_id: str, global_rate: float) -> PrintRate:
    """
    A `PrintRate` carrying the one figure the builder reads.
    """
    return PrintRate(
        print_id     = print_id,
        card_id      = print_id,
        name         = print_id,
        rarity       = CardRarity.TCG_COMMON,
        set_id       = "set",
        expansion_id = "expansion",
        series_id    = "series",
        card_rate    = global_rate,
        rarity_rate  = global_rate,
        set_rate     = global_rate,
        global_rate  = global_rate,
    )


def result(*odds: tuple[str, float]) -> WalkResult:
    """
    A `WalkResult` holding the given prints and their final odds.
    """
    return WalkResult(prints=tuple(rate(pid, value) for pid, value in odds))


def builder(**overrides) -> PoolBuilder:
    """
    A `PoolBuilder` — quiet by default, overridable per test.

    Takes the three settings directly, so this suite needs no
    `PoolsConfig`: the builder reads values, and `definitions`, the one
    field it never read, is the rest of that model.
    """
    return PoolBuilder(**{
        "warn_odds_deviation": None,
        **overrides,
    })


# ── Assembly ──────────────────────────────────────────────────────────────────

def test_a_pool_takes_its_id_from_the_definition(defn) -> None:
    pool = builder().build(defn("mine"), result(("a", 1.0)))

    assert pool.id == "mine"


def test_every_walked_print_carries_its_odds(defn) -> None:
    pool = builder().build(
        defn(), result(("a", 0.75), ("b", 0.25)),
    )

    assert pool.odds_of("a") == 0.75
    assert pool.odds_of("b") == 0.25


# ── Pruning ───────────────────────────────────────────────────────────────────

def test_prune_zeros_drops_undrawable_prints(defn) -> None:
    pool = builder(prune_zeros=True).build(
        defn(), result(("a", 0.5), ("dead", 0.0)),
    )

    assert "dead" not in pool
    assert pool.total_count == 1


def test_keeping_zeros_leaves_them_visible_but_undrawable(defn) -> None:
    pool = builder(prune_zeros=False).build(
        defn(), result(("a", 0.5), ("dead", 0.0)),
    )

    # The switch controls visibility, never behavior: rolling is identical
    # either way.
    assert "dead" in pool
    assert pool.total_count == 2
    assert pool.print_count == 1


async def test_pruning_over_the_real_catalog(
    defn, walker: RateWalker,
) -> None:
    walk = walker.walk(defn())

    pruned = builder(prune_zeros=True).build(defn(), walk)
    kept   = builder(prune_zeros=False).build(defn(), walk)

    assert pruned.total_count == DRAWABLE_PRINTS
    assert kept.total_count == TOTAL_PRINTS
    assert pruned.print_count == kept.print_count
    assert pruned.total_odds == pytest.approx(kept.total_odds)


# ── Validation ────────────────────────────────────────────────────────────────

def test_a_pool_with_nothing_drawable_raises_when_strict(defn) -> None:
    with pytest.raises(EmptyPoolError) as raised:
        builder(strict_validation=True).build(
            defn("empty"), WalkResult(),
        )

    assert raised.value.pool_id == "empty"


def test_a_pool_of_only_zero_odds_prints_raises_when_strict(defn) -> None:
    # v1 checked whether the odds mapping had entries, so this pool passed
    # validation and failed at the first draw instead.
    with pytest.raises(EmptyPoolError):
        builder(strict_validation=True, prune_zeros=False).build(
            defn("dead"), result(("a", 0.0), ("b", 0.0)),
        )


def test_an_empty_pool_only_warns_when_not_strict(defn, caplog) -> None:
    with caplog.at_level(logging.WARNING, logger="pools.builder"):
        pool = builder(strict_validation=False).build(
            defn("empty"), WalkResult(),
        )

    assert pool.is_empty
    assert "no drawable prints" in caplog.text


# ── Odds audit ────────────────────────────────────────────────────────────────

def test_an_unfiltered_pool_that_loses_odds_warns(defn, caplog) -> None:
    # Nothing is filtered, so the odds must total 1.0. Anything less means
    # a mis-authored weight or a set whose rarity chances do not sum to 100.
    with caplog.at_level(logging.WARNING, logger="pools.builder"):
        builder(warn_odds_deviation=0.01).build(
            defn("leaky"), result(("a", 0.5), ("b", 0.2)),
        )

    assert "off 1.0" in caplog.text


def test_an_unfiltered_pool_that_totals_one_is_quiet(defn, caplog) -> None:
    with caplog.at_level(logging.WARNING, logger="pools.builder"):
        builder(warn_odds_deviation=0.01).build(
            defn("sound"), result(("a", 0.5), ("b", 0.5)),
        )

    assert caplog.text == ""


def test_a_filtered_pool_is_never_audited(defn, caplog) -> None:
    # A filtered pool totals less by exactly what it removed, which is not
    # a fault — and not a figure this check could second-guess.
    filtered = PoolDefinition(id="filtered", exclude={"flags": ["promo"]})

    with caplog.at_level(logging.WARNING, logger="pools.builder"):
        builder(warn_odds_deviation=0.01).build(
            filtered, result(("a", 0.3)),
        )

    assert caplog.text == ""


def test_the_audit_can_be_switched_off(defn, caplog) -> None:
    with caplog.at_level(logging.WARNING, logger="pools.builder"):
        builder(warn_odds_deviation=None).build(
            defn("leaky"), result(("a", 0.1)),
        )

    assert caplog.text == ""


# ── Summary ───────────────────────────────────────────────────────────────────

def test_the_build_summary_reports_counts_and_odds(defn, caplog) -> None:
    with caplog.at_level(logging.DEBUG, logger="pools.builder"):
        builder().build(
            defn("summarised"), result(("a", 0.5), ("dead", 0.0)),
        )

    assert "[POOL] 'summarised' - 1 print(s) (1 pruned)" in caplog.text


def test_the_summary_omits_prunes_when_there_were_none(defn, caplog) -> None:
    with caplog.at_level(logging.DEBUG, logger="pools.builder"):
        builder().build(
            defn("clean"), result(("a", 1.0)),
        )

    assert "pruned" not in caplog.text

