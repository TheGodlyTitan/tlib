from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import date

import pytest

from tests.database.helpers import persist
from tests.database.factories import (
    build_print,
    build_card,
)
from lib.enums import (
    SeriesCategory,
    SeriesEra,
    ExpansionType,
    CardSupertype,
    CardSubtypes,
    CardEnergy,
    CardRarity,
    PrintFlags,
)

if TYPE_CHECKING:
    from typing import Callable
    from database.types import AsyncSession
    from api.content import Catalog


def ids(rows) -> set[str]:
    return {r.id for r in rows}


# ── Indexes ───────────────────────────────────────────────────────────────────

async def test_cards_by_rarity_is_indexed(store: Catalog) -> None:
    result = store.cards_by_rarity(CardRarity.TCG_COMMON)

    assert ids(result) == {"base_set-2", "base_set-10"}


async def test_cards_by_supertype_is_indexed(store: Catalog) -> None:
    assert ids(store.cards_by_supertype(CardSupertype.TRAINER)) == {"base_set-101"}


async def test_cards_by_artist_is_indexed(store: Catalog) -> None:
    result = store.cards_by_artist("Ken Sugimori")

    assert ids(result) == {"base_set-101", "base_set-SV1", "promo_set-1"}


async def test_an_unknown_index_key_returns_empty(store: Catalog) -> None:
    # A missing key is a normal answer, not an error.
    assert store.cards_by_rarity(CardRarity.PKT_CROWN_RARE) == ()
    assert store.cards_by_artist("Nobody") == ()
    assert store.cards_by_pokedex(9999) == ()


async def test_a_dual_energy_card_is_indexed_under_both_types(
    store: Catalog,
) -> None:
    # build_multi, not build — Charizard is FIRE|COLORLESS and has to be
    # findable by either.
    assert "base_holo-4" in ids(store.cards_by_energy(CardEnergy.FIRE))
    assert "base_holo-4" in ids(store.cards_by_energy(CardEnergy.COLORLESS))


async def test_a_multi_subtype_card_is_indexed_under_both(store: Catalog) -> None:
    assert "base_holo-4" in ids(store.cards_by_subtype(CardSubtypes.BASIC))
    assert "base_holo-4" in ids(store.cards_by_subtype(CardSubtypes.EX))


async def test_a_shared_pokedex_number_indexes_both_cards(store: Catalog) -> None:
    # Charizard and Shining Charizard are both #6.
    assert ids(store.cards_by_pokedex(6)) == {"base_holo-4", "base_set-SV1"}


async def test_prints_by_variant_is_indexed(store: Catalog) -> None:
    assert ids(store.prints_by_variant("1st Edition")) == {"base_holo-4a"}
    # None is the primary-print bucket — one per card.
    assert len(store.prints_by_variant(None)) == 6


async def test_prints_by_flags_matches_any_overlap(store: Catalog) -> None:
    result = store.prints_by_flags(PrintFlags.CHASE | PrintFlags.ERROR)

    assert {p.variant for p in result} == {"1st Edition", "Shadowless"}


async def test_prints_by_flags_strict_requires_an_exact_match(
    store: Catalog,
) -> None:
    loose = store.prints_by_flags(PrintFlags.PROMO)
    strict = store.prints_by_flags(PrintFlags.PROMO, strict=True)

    # Shadowless is ERROR|PROMO, so it matches loosely but not strictly.
    assert {p.variant for p in loose} == {"Shadowless"}
    assert strict == ()


# ── Scoped Queries ────────────────────────────────────────────────────────────

async def test_a_container_scopes_its_own_card_queries(store: Catalog) -> None:
    # The same question, scoped: the store's index spans the catalog, a
    # container's scan spans only itself.
    base_set = store.set("base_set")

    assert ids(base_set.cards_by_rarity(CardRarity.TCG_COMMON)) == {
        "base_set-2", "base_set-10",
    }
    assert base_set.cards_by_rarity(CardRarity.TCG_RARE_HOLO) == ()
    assert "base_holo-4" in ids(store.cards_by_rarity(CardRarity.TCG_RARE_HOLO))


async def test_container_energy_queries_accept_a_bitmask(store: Catalog) -> None:
    # Unlike the store index, which buckets one type per key, a container
    # scan can answer "any of these".
    series = store.series_by_id("tcg_base")

    result = series.cards_by_energy(CardEnergy.FIRE | CardEnergy.GRASS)

    assert ids(result) == {"base_set-2", "base_set-SV1", "base_holo-4"}


async def test_the_none_flag_matches_nothing(store: Catalog) -> None:
    series = store.series_by_id("tcg_base")

    assert series.cards_by_energy(CardEnergy.NONE) == ()
    assert series.cards_by_subtype(CardSubtypes.NONE) == ()


async def test_containers_expose_what_is_actually_present(store: Catalog) -> None:
    base_set = store.set("base_set")

    assert base_set.rarities_present == frozenset({
        CardRarity.TCG_COMMON, CardRarity.TCG_RARE,
    })
    assert base_set.artists == frozenset({"Mitsuhiro Arita", "Ken Sugimori"})
    assert CardEnergy.LIGHTNING in base_set.energies_present


# ── Stats ─────────────────────────────────────────────────────────────────────

async def test_card_stats_are_precomputed_per_container(store: Catalog) -> None:
    base_set = store.set("base_set")
    stats = base_set.card_stats

    assert stats.total == 4
    assert stats.secret == 1
    assert stats.common == 2
    assert stats.rare == 2
    assert stats.pokemon == 3
    assert stats.trainer == 1


async def test_stats_roll_up_the_hierarchy(store: Catalog) -> None:
    series = store.series_by_id("tcg_base")
    category = series.category

    assert series.card_stats.total == 6
    assert category.card_stats.total == 6
    assert store.card_stats.total == 6


async def test_stats_agree_with_the_equivalent_scan(store: Catalog) -> None:
    # The precomputed counts and the on-demand lists must not drift —
    # four hand-maintained copies of this pair is what v1 got wrong.
    for container in (
        store.set("base_set"),
        store.expansion("base1"),
        store.series_by_id("tcg_base"),
        store.category(SeriesCategory.OFFICIAL),
    ):
        assert container.card_stats.total == len(container.cards)
        assert container.card_stats.secret == len(container.secret_cards)
        assert container.card_stats.common == len(container.common_cards)
        assert container.card_stats.rare == len(container.rare_cards)
        assert container.card_stats.pokemon == len(container.pokemon_cards)
        assert container.card_stats.trainer == len(container.trainer_cards)
        assert container.print_stats.total == len(container.prints)
        assert container.print_stats.primary == len(container.primary_prints)
        assert container.print_stats.variant == len(container.variant_prints)


async def test_print_stats_count_flags(store: Catalog) -> None:
    stats = store.expansion("base1").print_stats

    assert stats.total == 7
    assert stats.primary == 5
    assert stats.variant == 2
    assert stats.chase == 1
    assert stats.error == 1
    assert stats.promo == 1


# ── Rarity Chances ────────────────────────────────────────────────────────────

async def test_rarity_chances_are_ordered_most_common_first(
    store: Catalog,
) -> None:
    base_set = store.set("base_set")

    assert list(base_set.rarity_chances) == [
        CardRarity.TCG_COMMON, CardRarity.TCG_RARE,
    ]
    assert base_set.chance_of(CardRarity.TCG_COMMON) == 70.0


async def test_an_unconfigured_rarity_has_no_chance(store: Catalog) -> None:
    assert store.set("base_set").chance_of(CardRarity.PKT_CROWN_RARE) == 0.0


async def test_highest_and_lowest_chance_rarities(store: Catalog) -> None:
    base_set = store.set("base_set")

    assert base_set.highest_chance_rarity == (CardRarity.TCG_COMMON, 70.0)
    assert base_set.lowest_chance_rarity == (CardRarity.TCG_RARE, 30.0)


async def test_chance_extremes_are_none_for_a_set_with_no_rarities(
    session, build, catalog,
) -> None:
    # v1 called max()/min() unguarded, which raises ValueError here —
    # reachable for any set whose rarities are not yet authored.
    from tests.database.factories import build_set
    from tests.database.helpers import persist

    bare = build_set(catalog["base"].id, id="bare_set", name="Unauthored")
    await persist(session, bare)

    store = await build()
    found = store.set("bare_set")

    assert found.highest_chance_rarity is None
    assert found.lowest_chance_rarity is None
    assert found.rarity_count == 0


# ── Search ────────────────────────────────────────────────────────────────────

async def test_search_is_case_insensitive(store: Catalog) -> None:
    # Substring matching, so "Shining Charizard" matches too — the exact
    # match is what has to come first, which the ranking test covers.
    assert ids(store.search_cards("CHARIZARD")) == {"base_holo-4", "base_set-SV1"}
    assert store.search_cards("CHARIZARD")[0].id == "base_holo-4"


async def test_search_ignores_accents(store: Catalog) -> None:
    # Normalised once at build time, once per query — never per candidate.
    assert ids(store.search_series("oríginal")) == {"tcg_base"}


async def test_search_ranks_exact_matches_first(store: Catalog) -> None:
    # "Pikachu" is both a card name and a substring of nothing else here,
    # but the promo and base cards share it — both must come back.
    result = store.search_cards("Pikachu")

    assert ids(result) == {"base_set-10", "promo_set-1"}


async def test_search_ranks_prefix_above_substring(store: Catalog) -> None:
    # "Charizard" is exact for one card and a suffix of "Shining
    # Charizard" — the exact match sorts first.
    result = store.search_cards("Charizard")

    assert result[0].id == "base_holo-4"
    assert ids(result) == {"base_holo-4", "base_set-SV1"}


async def test_search_respects_the_limit(store: Catalog) -> None:
    assert len(store.search_cards("a", limit=2)) == 2


async def test_a_blank_search_returns_the_alphabetical_head(
    store: Catalog,
) -> None:
    # An autocomplete fires before the first keystroke, so a blank query
    # has to answer with something rather than nothing.
    names = [card.name for card in store.search_cards("")]

    assert names == sorted(names)
    assert len(names) == len(store.card_list)
    assert len(store.search_cards("   ", limit=2)) == 2


async def test_every_level_is_searchable(store: Catalog) -> None:
    # v1 only prepared an index for cards and re-lowercased every
    # candidate inline for the other three.
    assert ids(store.search_series("Original")) == {"tcg_base"}
    assert ids(store.search_expansions("Base")) == {"base1"}
    assert ids(store.search_sets("Base")) == {"base_set", "base_holo"}


# ── Filters ───────────────────────────────────────────────────────────────────

async def test_find_cards_ands_its_filters(store: Catalog) -> None:
    result = store.find_cards(
        set_id=("base_set"), supertype=CardSupertype.POKEMON, is_secret=False,
    )

    assert ids(result) == {"base_set-2", "base_set-10"}


async def test_find_cards_with_no_filters_returns_everything(
    store: Catalog,
) -> None:
    assert len(store.find_cards()) == 6


async def test_find_cards_narrows_before_scanning(store: Catalog) -> None:
    # Pinning a set means the candidate pool is that set's four cards,
    # not the catalog's six. Observable via the result, and the point of
    # _narrowest_cards.
    assert ids(store.find_cards(set_id="base_set")) == {
        "base_set-2", "base_set-10", "base_set-101", "base_set-SV1",
    }
    assert ids(store.find_cards(rarity=CardRarity.TCG_RARE_HOLO)) == {"base_holo-4"}


async def test_find_cards_for_an_unknown_scope_returns_empty(
    store: Catalog,
) -> None:
    assert store.find_cards(set_id="no_such_set") == ()
    assert store.find_cards(series_id="no_such_series") == ()


async def test_find_cards_folds_case_and_accents_in_a_name(
    store: Catalog,
) -> None:
    # The name goes through card_search rather than a comparison in the
    # AND chain, so it gets the index's fold for free. A folded
    # comparison written here would have to reimplement it.
    result = store.find_cards(name="chArIzárd")

    assert ids(result) == {"base_holo-4", "base_set-SV1"}


async def test_find_cards_keeps_the_search_ranking_for_a_name(
    catalog: dict,
    session: AsyncSession,
    build:   Callable,
) -> None:
    """
    Ranked exact first, so "Charizard" beats both cards that merely
    contain it.

    The `store` fixture cannot pin this on its own: its two Charizard
    matches happen to sort by ID in the same order the index ranks them,
    so a folded comparison in the AND chain passes too. The extra card
    exists to break that tie, with an ID ahead of the exact match's and
    a name that only contains it.
    """
    extra = build_card(
        catalog["base_set"].id, id="aa_set-1", name="Alpha Charizard",
        number="999", rarity=CardRarity.TCG_COMMON,
        supertype=CardSupertype.POKEMON, subtypes=CardSubtypes.BASIC,
        energy=CardEnergy.FIRE, artist="Ken Sugimori",
    )
    await persist(session, extra)
    await persist(session, build_print(extra.id))

    store = await build({"measure_size": False, "check_integrity": False})
    result = store.find_cards(name="Charizard")

    assert [card.id for card in store.card_list][0] == "aa_set-1"
    assert [card.id for card in result][0] == "base_holo-4"
    assert ids(result) == {"base_holo-4", "base_set-SV1", "aa_set-1"}


async def test_a_name_ands_with_the_other_filters(store: Catalog) -> None:
    both   = store.find_cards(name="charizard")
    secret = store.find_cards(name="charizard", is_secret=True)

    assert ids(both) == {"base_holo-4", "base_set-SV1"}
    assert ids(secret) == {"base_set-SV1"}


async def test_a_name_matching_nothing_returns_empty(store: Catalog) -> None:
    assert store.find_cards(name="Mewtwo") == ()
    assert store.find_cards(name="Mewtwo", set_id="base_set") == ()


async def test_find_series_filters_by_era_and_category(store: Catalog) -> None:
    assert ids(store.find_series(era=SeriesEra.VINTAGE)) == {"tcg_base"}
    assert store.find_series(era=SeriesEra.MODERN) == ()
    assert ids(store.find_series(category=SeriesCategory.OFFICIAL)) == {"tcg_base"}


async def test_find_series_filters_by_release_window(store: Catalog) -> None:
    assert ids(store.find_series(released_after=date(1998, 1, 1))) == {"tcg_base"}
    assert store.find_series(released_before=date(1998, 1, 1)) == ()


async def test_find_expansions_filters_by_type(store: Catalog) -> None:
    assert ids(store.find_expansions(type=ExpansionType.PROMO)) == {"basep"}
    assert ids(store.find_expansions(type=ExpansionType.REGULAR)) == {"base1"}


async def test_find_sets_filters_by_subset_status(store: Catalog) -> None:
    assert ids(store.find_sets(is_subset=True)) == {"base_holo"}
    assert ids(store.find_sets(expansion_id="base1", is_subset=False)) == {"base_set"}


async def test_find_sets_filters_by_configured_rarity(store: Catalog) -> None:
    result = store.find_sets(rarity=CardRarity.TCG_RARE_HOLO)

    assert ids(result) == {"base_holo"}


# ── Series / Category Helpers ─────────────────────────────────────────────────

async def test_expansions_by_type_replaces_the_five_v1_properties(
    store: Catalog,
) -> None:
    series = store.series_by_id("tcg_base")

    assert ids(series.expansions_by_type(ExpansionType.REGULAR)) == {"base1"}
    assert ids(series.expansions_by_type(ExpansionType.PROMO)) == {"basep"}
    assert series.expansions_by_type(ExpansionType.ENERGY) == ()
    assert series.expansion_types_present == frozenset({
        ExpansionType.REGULAR, ExpansionType.PROMO,
    })


async def test_a_category_reaches_everything_beneath_it(store: Catalog) -> None:
    category = store.category(SeriesCategory.OFFICIAL)

    assert category.series_count == 1
    assert category.expansion_count == 2
    assert category.set_count == 3
    assert category.card_count == 6
    assert category.eras_present == frozenset({SeriesEra.VINTAGE})


async def test_a_category_exposes_its_display_label(store: Catalog) -> None:
    category = store.category(SeriesCategory.OFFICIAL)

    assert category.label == "Official TCG"


async def test_a_set_finds_its_card_by_collector_number(store: Catalog) -> None:
    base_set = store.set("base_set")

    assert base_set.card_by_number("10").id == "base_set-10"
    assert base_set.card_by_number("999") is None


# ── Missing Lookups ───────────────────────────────────────────────────────────

@pytest.mark.parametrize(
    "method",
    ["series_by_id", "expansion", "set", "card", "print"],
)
async def test_an_unknown_id_returns_none(store: Catalog, method) -> None:
    assert getattr(store, method)("does-not-exist") is None


async def test_an_absent_category_returns_none(store: Catalog) -> None:
    assert store.category(SeriesCategory.POCKET) is None
