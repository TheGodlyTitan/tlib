from __future__ import annotations
from typing import TYPE_CHECKING

import pytest

from pools import PoolDefinition, PoolFilter

from .conftest import DRAWABLE_PRINTS, TOTAL_PRINTS, SET_ODDS, ODDS

if TYPE_CHECKING:
    from api.content import Catalog
    from pools import RateWalker


# ── Rates ─────────────────────────────────────────────────────────────────────

async def test_an_unfiltered_walk_reaches_every_print(walk, print_ids) -> None:
    result = walk()

    assert result.print_count == TOTAL_PRINTS
    assert print_ids(result) == set(ODDS)


async def test_an_unfiltered_walk_accounts_for_all_the_odds(walk) -> None:
    # Every print in the catalog is in, so the odds must total exactly 1.0.
    # A shortfall here is a weight or a rarity chance that does not add up.
    assert walk().total_odds() == pytest.approx(1.0)


@pytest.mark.parametrize(("print_id", "expected"), sorted(ODDS.items()))
async def test_global_odds_compound_every_level(
    walk, print_id: str, expected: float,
) -> None:
    odds = walk().odds()

    assert odds[print_id] == pytest.approx(expected)


async def test_scoped_rates_are_cumulative_from_the_inside_out(walk) -> None:
    # core-2a is Bulbasaur's variant: 25% of the card, the card is 3/4 of
    # the commons, the commons are 80% of the set, the set is 9/16 overall.
    rate = next(r for r in walk().prints if r.print_id == "core-2a")

    assert rate.card_rate   == pytest.approx(0.25)
    assert rate.rarity_rate == pytest.approx(0.75 * 0.25)
    assert rate.set_rate    == pytest.approx(0.80 * 0.75 * 0.25)
    assert rate.global_rate == pytest.approx(0.5625 * 0.80 * 0.75 * 0.25)


async def test_a_print_carries_its_ancestry(walk) -> None:
    rate = next(r for r in walk().prints if r.print_id == "core-2a")

    assert rate.card_id      == "core-2"
    assert rate.set_id       == "set_core"
    assert rate.expansion_id == "e_main"
    assert rate.series_id    == "s_main"


async def test_a_print_takes_its_display_name_from_the_graph(walk) -> None:
    # v1 carried `card_name` and `variant` separately and had the reporter
    # rebuild this string, duplicating a rule the print already owned.
    rates = {r.print_id: r.name for r in walk().prints}

    assert rates["core-2"]  == "Bulbasaur"
    assert rates["core-2a"] == "Bulbasaur [Holofoil]"


# ── Set rates ─────────────────────────────────────────────────────────────────

async def test_every_set_walked_is_recorded(walk) -> None:
    result = walk()

    assert {r.set_id for r in result.sets} == set(SET_ODDS)


@pytest.mark.parametrize(("set_id", "expected"), sorted(SET_ODDS.items()))
async def test_set_odds_compound_series_and_expansion(
    walk, set_id: str, expected: float,
) -> None:
    rate = next(r for r in walk().sets if r.set_id == set_id)

    assert rate.global_rate == pytest.approx(expected)


async def test_set_rates_are_scoped_to_their_ancestors(walk) -> None:
    core = next(r for r in walk().sets if r.set_id == "set_core")

    # 3/4 of its expansion, and its expansion is all of the series.
    assert core.expansion_rate == pytest.approx(0.75)
    assert core.series_rate    == pytest.approx(0.75)
    assert core.global_rate    == pytest.approx(0.5625)


async def test_print_counts_are_per_set(walk) -> None:
    counts = walk().print_counts()

    assert counts["set_core"] == 4
    assert counts["set_holo"] == 3
    assert counts["set_promo"] == 1


# ── Zero odds ─────────────────────────────────────────────────────────────────

async def test_a_zero_chance_print_is_walked_but_undrawable(walk) -> None:
    rate = next(r for r in walk().prints if r.print_id == "holo-4a")

    assert rate.global_rate == 0.0
    assert not rate.is_drawable


async def test_a_zero_weight_card_yields_zero_odds(walk) -> None:
    # The card is reachable — its rarity is configured and the walk visits
    # it — but it carries no weight against its siblings.
    rate = next(r for r in walk().prints if r.print_id == "holo-5")

    assert rate.global_rate == 0.0


async def test_drawable_prints_are_the_ones_with_odds(walk) -> None:
    drawable = [r for r in walk().prints if r.is_drawable]

    assert len(drawable) == DRAWABLE_PRINTS


# ── Include ───────────────────────────────────────────────────────────────────

async def test_include_by_series_admits_only_that_series(walk, print_ids) -> None:
    result = walk(include={"series_ids": ["s_side"]})

    assert print_ids(result) == {"promo-1"}


async def test_include_prunes_the_subtrees_it_rejects(walk) -> None:
    # The observable side of pruning: a set the include rules out is never
    # descended into, so it records no rate. v1 walked every set in the
    # catalog regardless and rejected its prints one at a time at the leaf.
    result = walk(include={"series_ids": ["s_side"]})

    assert {r.set_id for r in result.sets} == {"set_promo"}


async def test_include_by_rarity_skips_whole_rarity_buckets(walk, print_ids) -> None:
    result = walk(include={"rarities": ["tcg_rare"]})

    assert print_ids(result) == {"core-3"}


async def test_include_by_set_admits_only_that_set(walk, print_ids) -> None:
    result = walk(include={"set_ids": ["set_holo"]})

    assert print_ids(result) == {"holo-4", "holo-4a", "holo-5"}


async def test_include_by_variant_reaches_the_print_level(walk, print_ids) -> None:
    result = walk(include={"variants": ["Holofoil"]})

    assert print_ids(result) == {"core-2a"}


async def test_include_by_flags_reaches_the_print_level(walk, print_ids) -> None:
    result = walk(include={"flags": ["chase", "promo"]})

    assert print_ids(result) == {"core-2a", "promo-1"}


async def test_include_naming_nothing_real_admits_nothing(walk) -> None:
    result = walk(include={"set_ids": ["no_such_set"]})

    assert result.is_empty
    assert result.sets == ()


async def test_include_fields_and_together(walk, print_ids) -> None:
    result = walk(include={
        "series_ids": ["s_main"],
        "supertypes": ["pokemon"],
    })

    assert print_ids(result) == {"core-1", "core-2", "core-2a", "holo-4", "holo-4a"}


# ── Exclude ───────────────────────────────────────────────────────────────────

async def test_an_empty_exclude_removes_nothing(walk) -> None:
    assert walk(exclude={}).print_count == TOTAL_PRINTS


async def test_exclude_by_flags_removes_matching_prints(walk, print_ids) -> None:
    result = walk(exclude={"flags": ["promo", "error"]})

    assert print_ids(result) == {
        "core-1", "core-2", "core-2a", "core-3", "holo-4", "holo-5",
    }


async def test_exclude_by_supertype_removes_matching_cards(walk, print_ids) -> None:
    result = walk(exclude={"supertypes": ["energy", "trainer"]})

    assert print_ids(result) == {
        "core-1", "core-2", "core-2a", "holo-4", "holo-4a", "promo-1",
    }


async def test_exclude_by_series_prunes_that_whole_subtree(walk) -> None:
    result = walk(exclude={"series_ids": ["s_side"]})

    # Settled at the series level, so nothing under s_side is even visited.
    assert {r.set_id for r in result.sets} == {"set_core", "set_holo"}


async def test_exclude_by_secret_status_removes_matching_cards(walk, print_ids) -> None:
    result = walk(exclude={"is_secret": True})

    assert "core-3" not in print_ids(result)


# ── Both ──────────────────────────────────────────────────────────────────────

async def test_exclude_narrows_what_include_admitted(walk, print_ids) -> None:
    # The config shape v1 refused to load at all.
    result = walk(
        include = {"rarities": ["tcg_common", "tcg_rare"]},
        exclude = {"rarities": ["tcg_rare"]},
    )

    assert print_ids(result) == {"core-1", "core-2", "core-2a"}


async def test_exclude_can_empty_a_pool_include_filled(walk) -> None:
    result = walk(
        include = {"set_ids": ["set_promo"]},
        exclude = {"flags": ["promo"]},
    )

    assert result.is_empty


# ── Pruning equivalence ───────────────────────────────────────────────────────
#
# The walker decides eligibility on the way down, level by level, while
# `PoolFilter.matches` decides it at the leaf from a print alone. They have
# to agree for every definition, or the walk skips a subtree holding a
# print that matches — which is the one way this optimisation could be
# wrong, and the one way it would be invisible in the tests above.

EQUIVALENCE_CASES = [
    ("unfiltered",       {}),
    ("series",           {"include": {"series_ids": ["s_main"]}}),
    ("expansion",        {"include": {"expansion_ids": ["e_side"]}}),
    ("set",              {"include": {"set_ids": ["set_core", "set_promo"]}}),
    ("card",             {"include": {"card_ids": ["core-2"]}}),
    ("print",            {"include": {"print_ids": ["core-2a", "holo-5"]}}),
    ("rarity",           {"include": {"rarities": ["tcg_common", "tcg_rare_holo"]}}),
    ("artist",           {"include": {"artists": ["Alpha", "Gamma"]}}),
    ("pokedex",          {"include": {"pokedex": [25]}}),
    ("supertype",        {"include": {"supertypes": ["pokemon"]}}),
    ("subtype",          {"include": {"subtypes": ["ex"]}}),
    ("energy",           {"include": {"energies": ["fire", "grass"]}}),
    ("secret",           {"include": {"is_secret": True}}),
    ("variant",          {"include": {"variants": ["Holofoil", "Reverse"]}}),
    ("flags",            {"include": {"flags": ["chase"]}}),
    ("mixed levels",     {"include": {"series_ids": ["s_main"], "flags": ["chase"]}}),
    ("exclude flags",    {"exclude": {"flags": ["promo", "error"]}}),
    ("exclude series",   {"exclude": {"series_ids": ["s_side"]}}),
    ("exclude card",     {"exclude": {"card_ids": ["holo-5"]}}),
    ("exclude spanning", {"exclude": {"set_ids": ["set_core"], "variants": ["Holofoil"]}}),
    ("both",             {
        "include": {"supertypes": ["pokemon"]},
        "exclude": {"flags": ["promo"]},
    }),
    ("both narrowing",   {
        "include": {"rarities": ["tcg_common", "tcg_rare"]},
        "exclude": {"rarities": ["tcg_rare"]},
    }),
]


def _eligible_by_matching(store, defn: PoolDefinition) -> set[str]:
    """
    Every print the filters admit, decided one print at a time.

    The definition of correct, computed the slow way: no pruning, no
    ordering, just `matches` over the whole catalog.
    """
    include = defn.include
    exclude = None if defn.exclude.is_empty else defn.exclude

    return {
        str(print_.id)
        for print_ in store.print_list
        if (include is None or include.matches(print_))
        and not (exclude is not None and exclude.matches(print_))
    }


@pytest.mark.parametrize(
    "fields",
    [case for _, case in EQUIVALENCE_CASES],
    ids=[name for name, _ in EQUIVALENCE_CASES],
)
async def test_pruning_admits_exactly_what_matching_admits(
    store: Catalog, walker: RateWalker, print_ids, fields: dict,
) -> None:
    defn = PoolDefinition(id="equivalence", **fields)

    assert print_ids(walker.walk(defn)) == _eligible_by_matching(store, defn)


async def test_pruning_does_not_change_the_odds(
    store: Catalog, walker: RateWalker,
) -> None:
    # Weights are normalized against every sibling, filtered or not, so a
    # print's odds must not depend on which pool it was walked for.
    everything = walker.walk(PoolDefinition(id="all")).odds()
    pinned = walker.walk(
        PoolDefinition(id="pinned", include=PoolFilter(set_ids=["set_holo"])),
    ).odds()

    assert pinned == pytest.approx(
        {k: v for k, v in everything.items() if k in pinned}
    )


# ── Debug ─────────────────────────────────────────────────────────────────────

async def test_debug_logs_a_verdict_per_print(walk, caplog) -> None:
    import logging

    with caplog.at_level(logging.DEBUG, logger="pools.rates.walker"):
        walk(debug=True, exclude={"flags": ["promo"]})

    verdicts = [r.message for r in caplog.records if r.message.startswith("[")]

    assert any("ACCEPT" in message for message in verdicts)
    assert any("REJECT" in message and "matched exclude" in message
               for message in verdicts)


async def test_debug_is_silent_when_off(walk, caplog) -> None:
    import logging

    with caplog.at_level(logging.DEBUG, logger="pools.rates.walker"):
        walk()

    assert not [r for r in caplog.records if r.message.startswith("[")]
