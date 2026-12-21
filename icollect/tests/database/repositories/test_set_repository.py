from __future__ import annotations
from typing import TYPE_CHECKING

import pytest

from database.errors import DeleteRestrictedError
from lib.enums import CardRarity

from ..helpers import as_fields, ids
from ..factories import build_set
from ..contracts import (
    SoftDeleteContract,
    HardDeleteContract,
    RelationContract,
    CreateContract,
    SearchContract,
    UpdateContract,
    CountContract,
    ReadContract,
)

if TYPE_CHECKING:
    from database.repositories.content import (
        CardRepository,
        SetRepository,
    )


# ── Lifecycle ─────────────────────────────────────────────────────────────────

class TestSetLifecycle(
    CreateContract,
    ReadContract,
    UpdateContract,
    SoftDeleteContract,
    HardDeleteContract,
    CountContract,
    SearchContract,
    RelationContract,
):
    """
    SetRepository against the shared repository contracts.
    """

    update_value = "Renamed Set"

    @pytest.fixture
    def repo(self, set_repo):
        return set_repo

    @pytest.fixture
    def make_row(self, make_set):
        return make_set

    @pytest.fixture
    def new_fields(self, expansion):
        def fields(**overrides) -> dict:
            return as_fields(build_set(expansion.id, **overrides))
        return fields

    @pytest.fixture
    def make_blocker(self, make_card):
        async def blocker(row) -> None:
            await make_card(set_id=row.id)
        return blocker

    @pytest.fixture
    async def related_row(self, set_, make_rarity, make_card):
        await make_rarity(set_id=set_.id)
        await make_card(set_id=set_.id)
        return set_


# ── Declarations ──────────────────────────────────────────────────────────────

async def test_set_declares_the_expected_tiers(set_repo: SetRepository) -> None:
    assert set_repo.ENTITY == "set"
    assert set_repo.RESTRICTED_BY == "cards"
    assert set_repo.SEARCH_FIELDS == ("name", "id")
    # Sets have no natural chronology of their own — they inherit their
    # expansion's — so no default ordering is declared.
    assert set_repo.ORDER_BY == ()


# ── Filters ───────────────────────────────────────────────────────────────────

async def test_get_by_expansion_returns_only_that_expansion(
    set_repo: SetRepository,
    make_expansion,
    make_set,
) -> None:
    other = await make_expansion()
    mine  = await make_set()
    await make_set(expansion_id=other.id)

    assert ids(await set_repo.get_by_expansion(mine.expansion_id)) == {mine.id}


async def test_get_by_expansion_excludes_soft_deleted_sets(
    set_repo: SetRepository,
    make_set,
) -> None:
    removed = await make_set()
    await set_repo.soft_delete(removed.id)

    assert await set_repo.get_by_expansion(removed.expansion_id) == []


async def test_get_by_expansion_returns_empty_for_an_unknown_expansion(
    set_repo: SetRepository,
    make_set,
) -> None:
    await make_set()

    assert await set_repo.get_by_expansion("does-not-exist") == []


async def test_subsets_are_returned_alongside_primary_sets(
    set_repo: SetRepository,
    expansion,
    make_set,
) -> None:
    # is_subset is metadata, not a visibility switch — nothing in the
    # repository filters on it.
    primary = await make_set(is_subset=False)
    subset  = await make_set(is_subset=True)

    result = await set_repo.get_by_expansion(expansion.id)

    assert ids(result) == {primary.id, subset.id}


# ── Rarities [Create] ─────────────────────────────────────────────────────────

async def test_create_stores_the_given_rarities(
    set_repo: SetRepository,
    expansion,
) -> None:
    row = await set_repo.create(
        rarities={CardRarity.TCG_COMMON: 70.0, CardRarity.TCG_RARE: 30.0},
        **as_fields(build_set(expansion.id)),
    )

    stored = await set_repo.get_rarities(row.id)
    assert {r.rarity: r.chance for r in stored} == {
        CardRarity.TCG_COMMON: 70.0,
        CardRarity.TCG_RARE:   30.0,
    }


@pytest.mark.parametrize("rarities", [None, {}], ids=["none", "empty"])
async def test_create_stores_no_rarities_when_none_are_given(
    set_repo: SetRepository,
    expansion,
    rarities,
) -> None:
    # None and {} are documented as equivalent on create — both mean
    # "this set has no rarities yet".
    row = await set_repo.create(
        rarities=rarities,
        **as_fields(build_set(expansion.id)),
    )

    assert await set_repo.get_rarities(row.id) == []


# ── Rarities [Read] ───────────────────────────────────────────────────────────

async def test_get_rarities_returns_only_that_sets_rarities(
    set_repo: SetRepository,
    make_set,
    make_rarity,
) -> None:
    mine  = await make_set()
    other = await make_set()
    await make_rarity(set_id=mine.id,  rarity=CardRarity.TCG_COMMON)
    await make_rarity(set_id=other.id, rarity=CardRarity.TCG_RARE)

    result = await set_repo.get_rarities(mine.id)

    assert [r.rarity for r in result] == [CardRarity.TCG_COMMON]


async def test_get_rarities_returns_empty_for_a_set_without_rarities(
    set_repo: SetRepository,
    set_,
) -> None:
    assert await set_repo.get_rarities(set_.id) == []


async def test_get_all_rarities_spans_every_set(
    set_repo: SetRepository,
    make_set,
    make_rarity,
) -> None:
    first  = await make_set()
    second = await make_set()
    await make_rarity(set_id=first.id,  rarity=CardRarity.TCG_COMMON)
    await make_rarity(set_id=second.id, rarity=CardRarity.TCG_RARE)

    result = await set_repo.get_all_rarities()

    assert {(r.set_id, r.rarity) for r in result} == {
        (first.id,  CardRarity.TCG_COMMON),
        (second.id, CardRarity.TCG_RARE),
    }


# ── Rarities [Update] ─────────────────────────────────────────────────────────

async def test_update_replaces_the_existing_rarities(
    set_repo: SetRepository,
    set_,
    make_rarity,
) -> None:
    await make_rarity(set_id=set_.id, rarity=CardRarity.TCG_COMMON, chance=100.0)

    await set_repo.update(set_.id, rarities={CardRarity.TCG_RARE: 100.0})

    stored = await set_repo.get_rarities(set_.id)
    assert [r.rarity for r in stored] == [CardRarity.TCG_RARE]


async def test_update_leaves_rarities_untouched_when_none_is_given(
    set_repo: SetRepository,
    set_,
    make_rarity,
) -> None:
    # None means "don't touch the rarities" — distinct from {}, which
    # clears them.
    await make_rarity(set_id=set_.id, rarity=CardRarity.TCG_COMMON)

    await set_repo.update(set_.id, name="Renamed", rarities=None)

    stored = await set_repo.get_rarities(set_.id)
    assert [r.rarity for r in stored] == [CardRarity.TCG_COMMON]


async def test_update_clears_rarities_when_given_an_empty_mapping(
    set_repo: SetRepository,
    set_,
    make_rarity,
) -> None:
    await make_rarity(set_id=set_.id, rarity=CardRarity.TCG_COMMON)

    await set_repo.update(set_.id, rarities={})

    assert await set_repo.get_rarities(set_.id) == []


async def test_update_does_not_touch_another_sets_rarities(
    set_repo: SetRepository,
    make_set,
    make_rarity,
) -> None:
    target, bystander = await make_set(), await make_set()
    await make_rarity(set_id=bystander.id, rarity=CardRarity.TCG_COMMON)

    await set_repo.update(target.id, rarities={CardRarity.TCG_RARE: 100.0})

    stored = await set_repo.get_rarities(bystander.id)
    assert [r.rarity for r in stored] == [CardRarity.TCG_COMMON]


async def test_update_of_a_soft_deleted_set_leaves_its_rarities_alone(
    set_repo: SetRepository,
    set_,
    make_rarity,
) -> None:
    # update() returns None for a row outside the visible scope, and
    # must bail before touching the children.
    await make_rarity(set_id=set_.id, rarity=CardRarity.TCG_COMMON)
    await set_repo.soft_delete(set_.id)

    result = await set_repo.update(set_.id, rarities={})

    assert result is None
    assert len(await set_repo.get_rarities(set_.id)) == 1


# ── Rarities [Delete] ─────────────────────────────────────────────────────────

async def test_deleting_a_set_takes_its_rarities_with_it(
    set_repo: SetRepository,
    make_set,
    make_rarity,
) -> None:
    # SetRarity is the one child in the content tree owned outright by
    # its parent. A bulk DELETE bypasses the ORM cascade, so the base
    # class's _before_delete hook is what clears them.
    row = await make_set()
    await make_rarity(set_id=row.id)

    await set_repo.delete(row.id)

    assert await set_repo.get_all_rarities() == []


async def test_soft_deleting_a_set_keeps_its_rarities(
    set_repo: SetRepository,
    set_,
    make_rarity,
) -> None:
    await make_rarity(set_id=set_.id)

    await set_repo.soft_delete(set_.id)

    assert len(await set_repo.get_rarities(set_.id)) == 1


async def test_a_restricted_delete_leaves_the_rarities_in_place(
    set_repo: SetRepository,
    make_set,
    make_rarity,
    make_card,
) -> None:
    # _before_delete runs inside the same transaction as the DELETE it
    # precedes, so a RESTRICT from a card must not leave the set
    # stripped of its rarities.
    row = await make_set()
    await make_rarity(set_id=row.id)
    await make_card(set_id=row.id)

    with pytest.raises(DeleteRestrictedError):
        await set_repo.delete(row.id)

    assert len(await set_repo.get_rarities(row.id)) == 1


# ── Counts ────────────────────────────────────────────────────────────────────

async def test_count_by_expansion_counts_only_that_expansion(
    set_repo: SetRepository,
    expansion,
    make_expansion,
    make_set,
) -> None:
    other = await make_expansion()
    await make_set()
    await make_set()
    await make_set(expansion_id=other.id)

    assert await set_repo.count_by_expansion(expansion.id) == 2


async def test_count_by_expansion_excludes_soft_deleted_sets(
    set_repo: SetRepository,
    expansion,
    make_set,
) -> None:
    await make_set()
    removed = await make_set()
    await set_repo.soft_delete(removed.id)

    assert await set_repo.count_by_expansion(expansion.id) == 1


# ── Protected Delete ──────────────────────────────────────────────────────────

async def test_delete_succeeds_once_the_cards_are_gone(
    set_repo: SetRepository,
    card_repo: CardRepository,
    make_set,
    make_card,
) -> None:
    row = await make_set()
    child = await make_card(set_id=row.id)

    await card_repo.delete(child.id)
    await set_repo.delete(row.id)

    assert await set_repo.get(row.id) is None


async def test_soft_deleted_cards_still_restrict_deleting_their_set(
    set_repo: SetRepository,
    card_repo: CardRepository,
    make_set,
    make_card,
) -> None:
    row = await make_set()
    child = await make_card(set_id=row.id)
    await card_repo.soft_delete(child.id)

    with pytest.raises(DeleteRestrictedError):
        await set_repo.delete(row.id)
