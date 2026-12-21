from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import FrozenInstanceError

import pytest

from lib.enums import (
    SeriesCategory,
    ExpansionType,
    CardSupertype,
    CardEnergy,
    CardRarity,
    PrintFlags,
)

if TYPE_CHECKING:
    from api.content import Catalog


# ── Build ─────────────────────────────────────────────────────────────────────

async def test_the_store_builds(store: Catalog) -> None:
    # v1 could not get this far: Print declared six hierarchy
    # fields the builder never passed, so construction raised TypeError.
    assert len(store.categories) == 1
    assert len(store.series) == 1
    assert len(store.expansions) == 2
    assert len(store.sets) == 3
    assert len(store.cards) == 6
    assert len(store.prints) == 8


async def test_an_empty_catalog_builds(build) -> None:
    store = await build()

    assert store.categories == {}
    assert store.card_list == ()
    assert store.card_stats.total == 0
    assert store.search_cards("anything") == ()


# ── Read Only ─────────────────────────────────────────────────────────────────

async def test_cached_objects_reject_mutation(store: Catalog) -> None:
    card = store.card("base_set-10")

    with pytest.raises(FrozenInstanceError):
        card.name = "Raichu"


async def test_the_store_rejects_mutation(store: Catalog) -> None:
    with pytest.raises(FrozenInstanceError):
        store.cards = {}


async def test_the_flat_maps_reject_mutation(store: Catalog) -> None:
    # MappingProxyType, not dict — a caller cannot slip an entry in.
    with pytest.raises(TypeError):
        store.cards["hax"] = None


async def test_set_rarities_reject_mutation(store: Catalog) -> None:
    base_set = store.set("base_set")

    with pytest.raises(TypeError):
        base_set.rarities[CardRarity.TCG_COMMON] = 1.0


async def test_child_collections_are_tuples(store: Catalog) -> None:
    # Tuples rather than lists throughout, so nothing can be appended to
    # a container's children after the build.
    card = store.card("base_holo-4")

    assert isinstance(card.prints, tuple)
    assert isinstance(store.set("base_set").cards, tuple)
    assert isinstance(store.expansion("base1").sets, tuple)
    assert isinstance(store.series_by_id("tcg_base").expansions, tuple)


# ── Upward Edges ──────────────────────────────────────────────────────────────

async def test_a_print_reaches_its_whole_ancestry(store: Catalog) -> None:
    # The headline of v2: object-to-object, no store round trip and no
    # denormalised ID strings in between.
    print_ = store.print("base_holo-4")

    assert print_.card.id == "base_holo-4"
    assert print_.set.id == "base_holo"
    assert print_.expansion.id == "base1"
    assert print_.series.id == "tcg_base"
    assert print_.series.category.type is SeriesCategory.OFFICIAL


async def test_a_card_reaches_its_whole_ancestry(store: Catalog) -> None:
    card = store.card("base_set-10")

    assert card.set.id == "base_set"
    assert card.expansion.id == "base1"
    assert card.series.id == "tcg_base"
    assert card.series.category.type is SeriesCategory.OFFICIAL


async def test_ancestor_ids_agree_with_the_objects(store: Catalog) -> None:
    card = store.card("base_set-10")

    assert card.set_id == card.set.id
    assert card.expansion_id == card.expansion.id
    assert card.series_id == card.series.id


async def test_the_graph_round_trips(store: Catalog) -> None:
    # Down and back up again lands on the same object, not a copy.
    series = store.series_by_id("tcg_base")

    assert series.expansions[0].series is series
    assert series.expansions[0].sets[0].expansion is series.expansions[0]
    assert series.cards[0].series is series


# ── Downward Edges ────────────────────────────────────────────────────────────

async def test_a_set_holds_its_cards(store: Catalog) -> None:
    base_set = store.set("base_set")

    assert {c.id for c in base_set.cards} == {
        "base_set-2", "base_set-10", "base_set-101", "base_set-SV1",
    }


async def test_descendants_are_flattened_at_every_level(store: Catalog) -> None:
    # A series exposes every card beneath it directly — v1 required
    # walking expansion -> set -> cards to get the same list.
    series = store.series_by_id("tcg_base")

    assert len(series.expansions) == 2
    assert len(series.sets) == 3
    assert len(series.cards) == 6
    assert len(series.prints) == 8


async def test_flattening_agrees_between_levels(store: Catalog) -> None:
    series = store.series_by_id("tcg_base")
    category = series.category

    from_sets = tuple(c for s in series.sets for c in s.cards)

    assert set(series.cards) == set(from_sets)
    assert set(category.cards) == set(series.cards)
    assert set(category.prints) == set(series.prints)


async def test_a_card_holds_its_prints_ordered_by_chance(store: Catalog) -> None:
    charizard = store.card("base_holo-4")

    assert charizard.print_count == 3
    chances = [p.chance for p in charizard.prints]
    assert chances == sorted(chances, reverse=True)


async def test_cards_are_held_in_collector_order(store: Catalog) -> None:
    # "2" before "10" before "101" — a plain string sort gets this wrong,
    # and non-numeric numbers sort last.
    base_set = store.set("base_set")

    assert [c.number for c in base_set.cards] == ["2", "10", "101", "SV1"]


async def test_an_expansion_holds_its_primary_set_first(store: Catalog) -> None:
    base = store.expansion("base1")

    assert base.sets[0].is_subset is False
    assert base.primary_set.id == "base_set"
    assert {s.id for s in base.subsets} == {"base_holo"}
    assert base.has_subsets is True


async def test_expansions_are_held_in_release_order(store: Catalog) -> None:
    series = store.series_by_id("tcg_base")

    dates = [e.release_date for e in series.expansions]
    assert dates == sorted(dates)
    assert series.oldest_expansion.id == "base1"
    assert series.newest_expansion.id == "basep"


# ── Prints ────────────────────────────────────────────────────────────────────

async def test_the_primary_print_is_the_unsuffixed_one(store: Catalog) -> None:
    charizard = store.card("base_holo-4")

    assert charizard.primary_print.variant is None
    assert charizard.primary_print.id == charizard.id
    assert charizard.variant_print_count == 2


async def test_print_name_includes_the_variant(store: Catalog) -> None:
    charizard = store.card("base_holo-4")
    first_ed = charizard.print_by_variant("1st Edition")

    assert charizard.primary_print.name == "Charizard"
    assert first_ed.name == "Charizard [1st Edition]"


async def test_print_artwork_falls_back_to_the_card(store: Catalog) -> None:
    # image_url is an override, so the fallback rule lives on the model
    # rather than in every caller.
    charizard = store.card("base_holo-4")
    variant = charizard.print_by_variant("1st Edition")

    assert variant.image_url is None
    assert variant.artwork_url == charizard.image_url


async def test_print_flags_are_readable_from_the_card(store: Catalog) -> None:
    charizard = store.card("base_holo-4")

    assert {p.variant for p in charizard.chase_prints} == {"1st Edition"}
    assert {p.variant for p in charizard.error_prints} == {"Shadowless"}
    assert {p.variant for p in charizard.promo_prints} == {"Shadowless"}


async def test_a_card_with_no_such_variant_returns_none(store: Catalog) -> None:
    assert store.card("base_set-10").print_by_variant("Holofoil") is None


# ── Identity ──────────────────────────────────────────────────────────────────

async def test_cached_objects_are_hashable_and_identity_compared(
    store: Catalog,
) -> None:
    # eq=False keeps identity semantics. Field-wise equality would
    # recurse card -> print -> card forever.
    card = store.card("base_set-10")

    assert card == store.card("base_set-10")
    assert card != store.card("base_set-2")
    assert len({card, store.card("base_set-10")}) == 1


# ── Metadata ──────────────────────────────────────────────────────────────────

async def test_the_store_records_how_it_was_built(store: Catalog) -> None:
    assert store.build_ms > 0
    assert store.built_at is not None
    # measure_size is off in the test config.
    assert store.size_mb is None
