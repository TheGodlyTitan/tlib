from __future__ import annotations
from typing import TYPE_CHECKING

import pytest

from lib.enums import (
    CardSupertype,
    CardSubtypes,
    CardEnergy,
    CardRarity,
    PrintFlags,
)

from pools import FilterScope, PoolFilter

if TYPE_CHECKING:
    from api.content import Catalog


# ── Emptiness ─────────────────────────────────────────────────────────────────

def test_a_filter_with_no_fields_is_empty() -> None:
    assert PoolFilter().is_empty


def test_a_populated_list_field_is_not_empty() -> None:
    assert not PoolFilter(rarities=["tcg_rare"]).is_empty


def test_a_populated_bitmask_is_not_empty() -> None:
    assert not PoolFilter(flags=["promo"]).is_empty
    assert not PoolFilter(subtypes=["basic"]).is_empty
    assert not PoolFilter(energies=["fire"]).is_empty


@pytest.mark.parametrize("value", [True, False])
def test_is_secret_is_populated_either_way(value: bool) -> None:
    # `is_secret=False` restricts to non-secret cards — a real constraint,
    # and the one field where a falsy value still counts.
    assert not PoolFilter(is_secret=value).is_empty


# ── Scope ─────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize(
    ("field", "value", "expected"),
    [
        ("series_ids",    ["s_main"],    FilterScope.SERIES),
        ("expansion_ids", ["e_main"],    FilterScope.EXPANSION),
        ("set_ids",       ["set_core"],  FilterScope.SET),
        ("card_ids",      ["core-1"],    FilterScope.CARD),
        ("rarities",      ["tcg_rare"],  FilterScope.CARD),
        ("artists",       ["Alpha"],     FilterScope.CARD),
        ("pokedex",       [25],          FilterScope.CARD),
        ("supertypes",    ["pokemon"],   FilterScope.CARD),
        ("subtypes",      ["basic"],     FilterScope.CARD),
        ("energies",      ["fire"],      FilterScope.CARD),
        ("print_ids",     ["core-2a"],   FilterScope.PRINT),
        ("variants",      ["Holofoil"],  FilterScope.PRINT),
        ("flags",         ["promo"],     FilterScope.PRINT),
    ],
)
def test_scope_is_the_level_a_field_is_decided_at(
    field: str, value: object, expected: FilterScope,
) -> None:
    assert PoolFilter(**{field: value}).scope is expected


def test_scope_is_the_deepest_populated_field() -> None:
    # A filter is only settled once its deepest field has been decided.
    mixed = PoolFilter(series_ids=["s_main"], variants=["Holofoil"])

    assert mixed.scope is FilterScope.PRINT


def test_settles_by_holds_from_its_own_level_downward() -> None:
    at_set = PoolFilter(set_ids=["set_core"])

    assert not at_set.settles_by(FilterScope.SERIES)
    assert not at_set.settles_by(FilterScope.EXPANSION)
    assert at_set.settles_by(FilterScope.SET)
    assert at_set.settles_by(FilterScope.CARD)
    assert at_set.settles_by(FilterScope.PRINT)


# ── Coercion ──────────────────────────────────────────────────────────────────

def test_a_bare_scalar_is_accepted_where_a_list_is_expected() -> None:
    # v1 iterated the string character by character, and tried to build a
    # rarity out of "t".
    assert PoolFilter(rarities="tcg_rare").rarities == [CardRarity.TCG_RARE]


def test_a_yaml_null_reads_as_an_empty_list() -> None:
    # `rarities:` with nothing under it failed validation outright in v1.
    assert PoolFilter(rarities=None, set_ids=None).is_empty


def test_rarity_slugs_become_enum_members() -> None:
    parsed = PoolFilter(rarities=["tcg_rare", CardRarity.TCG_COMMON])

    assert parsed.rarities == [CardRarity.TCG_RARE, CardRarity.TCG_COMMON]


def test_supertype_names_become_enum_members() -> None:
    assert PoolFilter(supertypes=["energy"]).supertypes == [CardSupertype.ENERGY]


def test_name_lists_fold_into_bitmasks() -> None:
    parsed = PoolFilter(
        subtypes = ["basic", "ex"],
        energies = ["fire", "colorless"],
        flags    = ["promo", "error"],
    )

    assert parsed.subtypes == CardSubtypes.BASIC | CardSubtypes.EX
    assert parsed.energies == CardEnergy.FIRE | CardEnergy.COLORLESS
    assert parsed.flags    == PrintFlags.PROMO | PrintFlags.ERROR


def test_a_bitmask_passes_through_unchanged() -> None:
    assert PoolFilter(flags=PrintFlags.CHASE).flags is PrintFlags.CHASE


# ── values_on ─────────────────────────────────────────────────────────────────

def test_values_on_reads_a_list_field() -> None:
    filter = PoolFilter(rarities=["tcg_rare", "tcg_common"])

    assert filter.values_on("rarities") == {
        CardRarity.TCG_RARE, CardRarity.TCG_COMMON,
    }


def test_values_on_decomposes_a_bitmask() -> None:
    filter = PoolFilter(flags=["promo", "error"])

    assert filter.values_on("flags") == {PrintFlags.PROMO, PrintFlags.ERROR}


def test_values_on_wraps_a_lone_bool() -> None:
    assert PoolFilter(is_secret=True).values_on("is_secret") == {True}


def test_values_on_an_unpopulated_field_is_empty() -> None:
    assert PoolFilter().values_on("rarities") == frozenset()


# ── Matching ──────────────────────────────────────────────────────────────────
#
# Every case reads its print out of the built store, so the filter is
# tested against the same graph objects the walker hands it. v1 needed a
# five-field `PrintContext` assembled by hand to do this at all.

@pytest.mark.parametrize(
    ("fields", "expected"),
    [
        # Identity, at every level.
        ({"series_ids":    ["s_main"]},            True),
        ({"series_ids":    ["s_side"]},            False),
        ({"expansion_ids": ["e_main"]},            True),
        ({"expansion_ids": ["e_side"]},            False),
        ({"set_ids":       ["set_core"]},          True),
        ({"set_ids":       ["set_holo"]},          False),
        ({"card_ids":      ["core-2"]},            True),
        ({"card_ids":      ["core-1"]},            False),
        ({"print_ids":     ["core-2a"]},           True),
        ({"print_ids":     ["core-2"]},            False),
        # Card attributes.
        ({"rarities":      ["tcg_common"]},        True),
        ({"rarities":      ["tcg_rare"]},          False),
        ({"artists":       ["Beta"]},              True),
        ({"artists":       ["Alpha"]},             False),
        ({"pokedex":       [1]},                   True),
        ({"pokedex":       [25]},                  False),
        ({"supertypes":    ["pokemon"]},           True),
        ({"supertypes":    ["trainer"]},           False),
        ({"subtypes":      ["basic"]},             True),
        ({"subtypes":      ["ex"]},                False),
        ({"energies":      ["grass"]},             True),
        ({"energies":      ["fire"]},              False),
        ({"is_secret":     False},                 True),
        ({"is_secret":     True},                  False),
        # Print attributes.
        ({"variants":      ["Holofoil"]},          True),
        ({"variants":      ["Reverse"]},           False),
        ({"flags":         ["chase"]},             True),
        ({"flags":         ["promo"]},             False),
    ],
)
async def test_matches_one_field_at_a_time(
    store: Catalog, fields: dict, expected: bool,
) -> None:
    # core-2a: Bulbasaur's "Holofoil" variant — common, Pokemon, basic,
    # grass, Beta, #1, not secret, CHASE.
    print_ = store.print("core-2a")

    assert PoolFilter(**fields).matches(print_) is expected


async def test_an_empty_filter_matches_everything(store: Catalog) -> None:
    # Which is exactly why an empty `include` is a config error and an
    # empty `exclude` is dropped before the walk.
    filter = PoolFilter()

    assert all(filter.matches(p) for p in store.print_list)


async def test_fields_and_together(store: Catalog) -> None:
    print_ = store.print("core-2a")

    assert PoolFilter(rarities=["tcg_common"], variants=["Holofoil"]).matches(print_)
    assert not PoolFilter(rarities=["tcg_rare"], variants=["Holofoil"]).matches(print_)


async def test_values_within_a_field_or_together(store: Catalog) -> None:
    filter = PoolFilter(rarities=["tcg_rare", "tcg_common"])

    assert filter.matches(store.print("core-2a"))
    assert filter.matches(store.print("core-3"))
    assert not filter.matches(store.print("holo-4"))


async def test_a_bitmask_matches_on_any_shared_bit(store: Catalog) -> None:
    # Charizard is FIRE|COLORLESS and BASIC|EX — either bit qualifies.
    charizard = store.print("holo-4")

    assert PoolFilter(energies=["fire"]).matches(charizard)
    assert PoolFilter(energies=["colorless"]).matches(charizard)
    assert PoolFilter(subtypes=["ex"]).matches(charizard)
    assert not PoolFilter(energies=["water"]).matches(charizard)


async def test_a_primary_print_has_no_variant_to_match(store: Catalog) -> None:
    assert not PoolFilter(variants=["Holofoil"]).matches(store.print("core-2"))


# ── Level predicates ──────────────────────────────────────────────────────────
#
# The walker prunes with these, and `matches` is their conjunction, so a
# disagreement between the two would be a filter that matches a print the
# walk never reaches. `test_walker.py` pins that equivalence end to end.

async def test_admits_reads_each_level_independently(store: Catalog) -> None:
    print_ = store.print("core-2a")
    filter = PoolFilter(set_ids=["set_core"], variants=["Holofoil"])

    assert filter.admits_series(print_.series)
    assert filter.admits_expansion(print_.expansion)
    assert filter.admits_set(print_.set)
    assert filter.admits_card(print_.card)
    assert filter.admits_print(print_)


async def test_admits_rarity_reads_the_rarities_field(store: Catalog) -> None:
    filter = PoolFilter(rarities=["tcg_rare"])

    assert filter.admits_rarity(CardRarity.TCG_RARE)
    assert not filter.admits_rarity(CardRarity.TCG_COMMON)


async def test_admits_rarity_ignores_a_filter_that_names_none(
    store: Catalog,
) -> None:
    assert PoolFilter(set_ids=["set_core"]).admits_rarity(CardRarity.TCG_COMMON)
