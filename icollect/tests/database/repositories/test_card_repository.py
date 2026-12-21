from __future__ import annotations
from typing import TYPE_CHECKING

import pytest
from sqlalchemy import select

from database.errors import DeleteRestrictedError
from database.models import PokedexNumber
from lib.enums import (
    CardSupertype,
    CardSubtypes,
    CardEnergy,
    CardRarity,
)

from ..helpers import as_fields, ids
from ..factories import build_card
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
        PrintRepository,
        CardRepository,
    )


# ── Lifecycle ─────────────────────────────────────────────────────────────────

class TestCardLifecycle(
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
    CardRepository against the shared repository contracts.
    """

    update_value = "Renamed Card"

    @pytest.fixture
    def repo(self, card_repo):
        return card_repo

    @pytest.fixture
    def make_row(self, make_card):
        return make_card

    @pytest.fixture
    def new_fields(self, set_):
        def fields(**overrides) -> dict:
            return as_fields(build_card(set_.id, **overrides))
        return fields

    @pytest.fixture
    def make_blocker(self, make_print):
        async def blocker(row) -> None:
            await make_print(card_id=row.id)
        return blocker

    @pytest.fixture
    async def related_row(self, card, make_print, make_pokedex):
        await make_print(card_id=card.id)
        await make_pokedex(1, card_id=card.id)
        return card


# ── Declarations ──────────────────────────────────────────────────────────────

async def test_card_declares_the_expected_tiers(card_repo: CardRepository) -> None:
    assert card_repo.ENTITY == "card"
    assert card_repo.RESTRICTED_BY == "prints"
    # CardRow.id is "{expansion}-{number}", so ordering by it groups cards by
    # expansion and — more importantly — makes LIMIT/OFFSET paging stable.
    assert card_repo.ORDER_BY == ("id",)
    # CardRow.id is the composite "{expansion}-{number}" — searching it
    # would match collector numbers, not cards.
    assert card_repo.SEARCH_FIELDS == ("name",)


# ── Pokedex [Create] ──────────────────────────────────────────────────────────

async def test_create_stores_the_given_pokedex_numbers(
    card_repo: CardRepository,
    set_,
) -> None:
    row = await card_repo.create(
        pokedex=[25, 26],
        **as_fields(build_card(set_.id)),
    )

    stored = await card_repo.get(row.id, load=["pokedex"])
    assert {entry.number for entry in stored.pokedex} == {25, 26}


@pytest.mark.parametrize("pokedex", [None, []], ids=["none", "empty"])
async def test_create_stores_no_pokedex_numbers_when_none_are_given(
    card_repo: CardRepository,
    set_,
    pokedex,
) -> None:
    row = await card_repo.create(
        pokedex=pokedex,
        **as_fields(build_card(set_.id)),
    )

    stored = await card_repo.get(row.id, load=["pokedex"])
    assert stored.pokedex == []


# ── Pokedex [Update] ──────────────────────────────────────────────────────────

async def test_update_replaces_the_existing_pokedex_numbers(
    card_repo: CardRepository,
    card,
    make_pokedex,
) -> None:
    await make_pokedex(25, card_id=card.id)

    await card_repo.update(card.id, pokedex=[1])

    stored = await card_repo.get(card.id, load=["pokedex"])
    assert [entry.number for entry in stored.pokedex] == [1]


async def test_update_leaves_pokedex_untouched_when_none_is_given(
    card_repo: CardRepository,
    card,
    make_pokedex,
) -> None:
    # None means "don't touch the numbers" — distinct from [], which
    # clears them.
    await make_pokedex(25, card_id=card.id)

    await card_repo.update(card.id, name="Renamed", pokedex=None)

    stored = await card_repo.get(card.id, load=["pokedex"])
    assert [entry.number for entry in stored.pokedex] == [25]


async def test_update_clears_pokedex_when_given_an_empty_list(
    card_repo: CardRepository,
    card,
    make_pokedex,
) -> None:
    await make_pokedex(25, card_id=card.id)

    await card_repo.update(card.id, pokedex=[])

    stored = await card_repo.get(card.id, load=["pokedex"])
    assert stored.pokedex == []


async def test_update_does_not_touch_another_cards_pokedex(
    card_repo: CardRepository,
    make_card,
    make_pokedex,
) -> None:
    target, bystander = await make_card(), await make_card()
    await make_pokedex(25, card_id=bystander.id)

    await card_repo.update(target.id, pokedex=[1])

    stored = await card_repo.get(bystander.id, load=["pokedex"])
    assert [entry.number for entry in stored.pokedex] == [25]


async def test_update_of_a_soft_deleted_card_leaves_its_pokedex_alone(
    card_repo: CardRepository,
    card,
    make_pokedex,
) -> None:
    await make_pokedex(25, card_id=card.id)
    await card_repo.soft_delete(card.id)

    result = await card_repo.update(card.id, pokedex=[])

    assert result is None
    stored = await card_repo.get_deleted(card.id, load=["pokedex"])
    assert [entry.number for entry in stored.pokedex] == [25]


# ── Filters [Scalar] ──────────────────────────────────────────────────────────

async def test_get_by_set_returns_only_that_set(
    card_repo: CardRepository,
    make_set,
    make_card,
) -> None:
    other = await make_set()
    mine  = await make_card()
    await make_card(set_id=other.id)

    assert ids(await card_repo.get_by_set(mine.set_id)) == {mine.id}


async def test_get_by_supertype_returns_only_that_supertype(
    card_repo: CardRepository,
    make_card,
) -> None:
    pokemon = await make_card(supertype=CardSupertype.POKEMON)
    await make_card(supertype=CardSupertype.TRAINER)

    result = await card_repo.get_by_supertype(CardSupertype.POKEMON)

    assert ids(result) == {pokemon.id}


async def test_get_by_rarity_returns_only_that_rarity(
    card_repo: CardRepository,
    make_card,
) -> None:
    common = await make_card(rarity=CardRarity.TCG_COMMON)
    await make_card(rarity=CardRarity.TCG_RARE)

    assert ids(await card_repo.get_by_rarity(CardRarity.TCG_COMMON)) == {common.id}


async def test_get_by_artist_returns_only_that_artist(
    card_repo: CardRepository,
    make_card,
) -> None:
    arita = await make_card(artist="Mitsuhiro Arita")
    await make_card(artist="Ken Sugimori")

    assert ids(await card_repo.get_by_artist("Mitsuhiro Arita")) == {arita.id}


async def test_get_by_artist_is_an_exact_match(
    card_repo: CardRepository,
    make_card,
) -> None:
    # Unlike search, the artist filter is equality — a partial name
    # matches nothing.
    await make_card(artist="Mitsuhiro Arita")

    assert await card_repo.get_by_artist("Mitsuhiro") == []


async def test_filters_exclude_soft_deleted_cards(
    card_repo: CardRepository,
    make_card,
) -> None:
    # One case is enough: the exclusion comes from _scope(), which every
    # filter runs through, not from anything any filter spells out.
    removed = await make_card(rarity=CardRarity.TCG_RARE)
    await card_repo.soft_delete(removed.id)

    assert await card_repo.get_by_rarity(CardRarity.TCG_RARE) == []


# ── Filters [Bitmask] ─────────────────────────────────────────────────────────

async def test_get_by_subtype_matches_any_overlapping_bit(
    card_repo: CardRepository,
    make_card,
) -> None:
    # The filter is `subtypes & query != 0`, not equality — a card
    # tagged BASIC|EX must come back when asked for either bit alone.
    multi = await make_card(subtypes=CardSubtypes.BASIC | CardSubtypes.EX)
    await make_card(subtypes=CardSubtypes.STAGE_2)

    assert ids(await card_repo.get_by_subtype(CardSubtypes.EX)) == {multi.id}


async def test_get_by_subtype_matches_a_combined_query(
    card_repo: CardRepository,
    make_card,
) -> None:
    basic   = await make_card(subtypes=CardSubtypes.BASIC)
    stage_2 = await make_card(subtypes=CardSubtypes.STAGE_2)
    await make_card(subtypes=CardSubtypes.ITEM)

    result = await card_repo.get_by_subtype(
        CardSubtypes.BASIC | CardSubtypes.STAGE_2
    )

    assert ids(result) == {basic.id, stage_2.id}


async def test_get_by_subtype_excludes_cards_with_no_overlap(
    card_repo: CardRepository,
    make_card,
) -> None:
    await make_card(subtypes=CardSubtypes.BASIC)

    assert await card_repo.get_by_subtype(CardSubtypes.ITEM) == []


async def test_get_by_subtype_never_matches_the_none_flag(
    card_repo: CardRepository,
    make_card,
) -> None:
    # NONE is zero, so `subtypes & NONE != 0` can never hold. Worth
    # pinning: it is the one query that is empty by construction.
    await make_card(subtypes=CardSubtypes.BASIC)

    assert await card_repo.get_by_subtype(CardSubtypes.NONE) == []


async def test_get_by_energy_matches_any_overlapping_bit(
    card_repo: CardRepository,
    make_card,
) -> None:
    dual = await make_card(energy=CardEnergy.FIRE | CardEnergy.COLORLESS)
    await make_card(energy=CardEnergy.WATER)

    assert ids(await card_repo.get_by_energy(CardEnergy.FIRE)) == {dual.id}


async def test_get_by_energy_excludes_cards_with_no_overlap(
    card_repo: CardRepository,
    make_card,
) -> None:
    await make_card(energy=CardEnergy.FIRE)

    assert await card_repo.get_by_energy(CardEnergy.WATER) == []


async def test_get_by_energy_never_matches_the_none_flag(
    card_repo: CardRepository,
    make_card,
) -> None:
    await make_card(energy=CardEnergy.FIRE)

    assert await card_repo.get_by_energy(CardEnergy.NONE) == []


# ── Filters [Pokedex] ─────────────────────────────────────────────────────────

async def test_get_by_pokedex_returns_only_cards_with_that_number(
    card_repo: CardRepository,
    make_card,
    make_pokedex,
) -> None:
    pikachu = await make_card()
    bulba   = await make_card()
    await make_pokedex(25, card_id=pikachu.id)
    await make_pokedex(1, card_id=bulba.id)

    assert ids(await card_repo.get_by_pokedex(25)) == {pikachu.id}


async def test_get_by_pokedex_returns_a_multi_pokedex_card_once(
    card_repo: CardRepository,
    make_card,
    make_pokedex,
) -> None:
    # TAG TEAM cards carry several Pokedex numbers. Without DISTINCT the
    # join would emit one row per number.
    tag_team = await make_card()
    await make_pokedex(25, card_id=tag_team.id)
    await make_pokedex(26, card_id=tag_team.id)

    assert [row.id for row in await card_repo.get_by_pokedex(25)] == [tag_team.id]


async def test_get_by_pokedex_returns_empty_for_an_unused_number(
    card_repo: CardRepository,
    card,
    make_pokedex,
) -> None:
    await make_pokedex(25, card_id=card.id)

    assert await card_repo.get_by_pokedex(1) == []


async def test_get_by_pokedex_ignores_cards_without_numbers(
    card_repo: CardRepository,
    make_card,
) -> None:
    await make_card()

    assert await card_repo.get_by_pokedex(25) == []


async def test_get_by_pokedex_excludes_soft_deleted_cards(
    card_repo: CardRepository,
    make_card,
    make_pokedex,
) -> None:
    removed = await make_card()
    await make_pokedex(25, card_id=removed.id)
    await card_repo.soft_delete(removed.id)

    assert await card_repo.get_by_pokedex(25) == []


# ── Secret Filter ─────────────────────────────────────────────────────────────
#
# Every read takes the same tri-state `secret` argument, so the three
# cases are asserted once against each of them.

SECRET_FILTERS = {
    "get_all":          (),
    "get_by_supertype": (CardSupertype.POKEMON,),
    "get_by_subtype":   (CardSubtypes.BASIC,),
    "get_by_energy":    (CardEnergy.COLORLESS,),
    "get_by_rarity":    (CardRarity.TCG_COMMON,),
    "get_by_artist":    ("Test Artist",),
    "get_by_pokedex":   (25,),
}


@pytest.fixture
async def secret_pair(make_card, make_pokedex):
    """
    Two cards identical but for `is_secret`, both carrying Pokedex 25 so
    every read in SECRET_FILTERS matches both.
    """
    secret = await make_card(is_secret=True)
    normal = await make_card(is_secret=False)
    await make_pokedex(25, card_id=secret.id)
    await make_pokedex(25, card_id=normal.id)
    return secret, normal


@pytest.mark.parametrize("method", SECRET_FILTERS)
async def test_secret_true_returns_only_secret_cards(
    card_repo: CardRepository,
    secret_pair,
    method,
) -> None:
    secret, _ = secret_pair

    result = await getattr(card_repo, method)(*SECRET_FILTERS[method], secret=True)

    assert ids(result) == {secret.id}


@pytest.mark.parametrize("method", SECRET_FILTERS)
async def test_secret_false_returns_only_ordinary_cards(
    card_repo: CardRepository,
    secret_pair,
    method,
) -> None:
    _, normal = secret_pair

    result = await getattr(card_repo, method)(*SECRET_FILTERS[method], secret=False)

    assert ids(result) == {normal.id}


@pytest.mark.parametrize("method", SECRET_FILTERS)
async def test_secret_none_returns_both(
    card_repo: CardRepository,
    secret_pair,
    method,
) -> None:
    secret, normal = secret_pair

    result = await getattr(card_repo, method)(*SECRET_FILTERS[method], secret=None)

    assert ids(result) == {secret.id, normal.id}


async def test_get_by_set_respects_the_secret_filter(
    card_repo: CardRepository,
    set_,
    secret_pair,
) -> None:
    # get_by_set needs the set fixture's ID, so it sits outside the
    # parametrized sweep above.
    secret, _ = secret_pair

    assert ids(await card_repo.get_by_set(set_.id, secret=True)) == {secret.id}


# ── Counts ────────────────────────────────────────────────────────────────────

async def test_count_by_set_counts_only_that_set(
    card_repo: CardRepository,
    set_,
    make_set,
    make_card,
) -> None:
    other = await make_set()
    await make_card()
    await make_card()
    await make_card(set_id=other.id)

    assert await card_repo.count_by_set(set_.id) == 2


async def test_count_by_rarity_counts_only_that_rarity(
    card_repo: CardRepository,
    make_card,
) -> None:
    await make_card(rarity=CardRarity.TCG_COMMON)
    await make_card(rarity=CardRarity.TCG_RARE)

    assert await card_repo.count_by_rarity(CardRarity.TCG_COMMON) == 1


async def test_count_by_supertype_counts_only_that_supertype(
    card_repo: CardRepository,
    make_card,
) -> None:
    await make_card(supertype=CardSupertype.POKEMON)
    await make_card(supertype=CardSupertype.TRAINER)

    assert await card_repo.count_by_supertype(CardSupertype.TRAINER) == 1


async def test_count_by_subtype_counts_overlapping_bits(
    card_repo: CardRepository,
    make_card,
) -> None:
    await make_card(subtypes=CardSubtypes.BASIC | CardSubtypes.EX)
    await make_card(subtypes=CardSubtypes.STAGE_2)

    assert await card_repo.count_by_subtype(CardSubtypes.EX) == 1


async def test_count_by_energy_counts_overlapping_bits(
    card_repo: CardRepository,
    make_card,
) -> None:
    await make_card(energy=CardEnergy.FIRE | CardEnergy.COLORLESS)
    await make_card(energy=CardEnergy.WATER)

    assert await card_repo.count_by_energy(CardEnergy.FIRE) == 1


async def test_count_by_artist_counts_only_that_artist(
    card_repo: CardRepository,
    make_card,
) -> None:
    await make_card(artist="Mitsuhiro Arita")
    await make_card(artist="Ken Sugimori")

    assert await card_repo.count_by_artist("Ken Sugimori") == 1


async def test_count_respects_the_secret_filter(
    card_repo: CardRepository,
    secret_pair,
) -> None:
    assert await card_repo.count(secret=True) == 1
    assert await card_repo.count(secret=False) == 1
    assert await card_repo.count() == 2


@pytest.mark.parametrize(
    ("method", "argument"),
    [
        ("count_by_rarity",    CardRarity.TCG_COMMON),
        ("count_by_supertype", CardSupertype.POKEMON),
        ("count_by_subtype",   CardSubtypes.BASIC),
        ("count_by_energy",    CardEnergy.COLORLESS),
        ("count_by_artist",    "Test Artist"),
    ],
)
async def test_counts_exclude_soft_deleted_cards(
    card_repo: CardRepository,
    make_card,
    method,
    argument,
) -> None:
    # Every count goes through _count, which applies _scope() before the
    # caller's filters — so none of these can drift apart.
    await make_card()
    removed = await make_card()
    await card_repo.soft_delete(removed.id)

    assert await getattr(card_repo, method)(argument) == 1


async def test_count_by_set_excludes_soft_deleted_cards(
    card_repo: CardRepository,
    set_,
    make_card,
) -> None:
    await make_card()
    removed = await make_card()
    await card_repo.soft_delete(removed.id)

    assert await card_repo.count_by_set(set_.id) == 1


async def test_count_by_pokedex_counts_a_multi_pokedex_card_once(
    card_repo: CardRepository,
    make_card,
    make_pokedex,
) -> None:
    # The second card is what makes this bite: a count that ignored its
    # own filter would come back as the size of the whole table.
    tag_team = await make_card()
    await make_pokedex(25, card_id=tag_team.id)
    await make_pokedex(26, card_id=tag_team.id)

    unrelated = await make_card()
    await make_pokedex(1, card_id=unrelated.id)

    assert await card_repo.count_by_pokedex(25) == 1


async def test_count_by_pokedex_excludes_soft_deleted_cards(
    card_repo: CardRepository,
    make_card,
    make_pokedex,
) -> None:
    removed = await make_card()
    await make_pokedex(25, card_id=removed.id)
    await card_repo.soft_delete(removed.id)

    assert await card_repo.count_by_pokedex(25) == 0


# ── Protected Delete ──────────────────────────────────────────────────────────

async def test_delete_succeeds_once_the_prints_are_gone(
    card_repo: CardRepository,
    print_repo: PrintRepository,
    make_card,
    make_print,
) -> None:
    row = await make_card()
    child = await make_print(card_id=row.id)

    await print_repo.delete(child.id)
    await card_repo.delete(row.id)

    assert await card_repo.get(row.id) is None


async def test_soft_deleted_prints_still_restrict_deleting_their_card(
    card_repo: CardRepository,
    print_repo: PrintRepository,
    make_card,
    make_print,
) -> None:
    row = await make_card()
    child = await make_print(card_id=row.id)
    await print_repo.soft_delete(child.id)

    with pytest.raises(DeleteRestrictedError):
        await card_repo.delete(row.id)


async def test_deleting_a_card_takes_its_pokedex_numbers_with_it(
    card_repo: CardRepository,
    session,
    make_card,
    make_pokedex,
) -> None:
    # PokedexNumber.card_id has no ondelete and CardRow.pokedex is viewonly,
    # so nothing but the _before_delete hook clears them.
    row = await make_card()
    await make_pokedex(25, card_id=row.id)

    await card_repo.delete(row.id)

    remaining = (await session.execute(
        select(PokedexNumber).where(PokedexNumber.card_id == row.id)
    )).scalars().all()
    assert remaining == []


async def test_a_restricted_delete_leaves_the_pokedex_numbers_in_place(
    card_repo: CardRepository,
    session,
    make_card,
    make_pokedex,
    make_print,
) -> None:
    row = await make_card()
    await make_pokedex(25, card_id=row.id)
    await make_print(card_id=row.id)

    with pytest.raises(DeleteRestrictedError):
        await card_repo.delete(row.id)

    remaining = (await session.execute(
        select(PokedexNumber).where(PokedexNumber.card_id == row.id)
    )).scalars().all()
    assert len(remaining) == 1


# ── Search ────────────────────────────────────────────────────────────────────

async def test_search_does_not_match_against_the_id(
    card_repo: CardRepository,
    make_card,
) -> None:
    # search on series and sets matches name-or-id; on cards it is
    # deliberately name-only, which SEARCH_FIELDS declares.
    row = await make_card(name="Charizard")

    assert await card_repo.search(row.id) == []


async def test_search_respects_the_secret_filter(
    card_repo: CardRepository,
    make_card,
) -> None:
    secret = await make_card(name="Shared Name", is_secret=True)
    await make_card(name="Shared Name", is_secret=False)

    assert ids(await card_repo.search("Shared", secret=True)) == {secret.id}
