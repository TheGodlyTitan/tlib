from __future__ import annotations
from typing import TYPE_CHECKING

import pytest

from database.repositories.repository import SearchableRepository
from database.errors import DeleteRestrictedError
from lib.enums import PrintFlags

from ..helpers import as_fields, ids
from ..factories import build_print
from ..contracts import (
    SoftDeleteContract,
    HardDeleteContract,
    RelationContract,
    CreateContract,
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

class TestPrintLifecycle(
    CreateContract,
    ReadContract,
    UpdateContract,
    SoftDeleteContract,
    HardDeleteContract,
    CountContract,
    RelationContract,
):
    """
    PrintRepository against the shared repository contracts.

    No `SearchContract` — a print has no name of its own, so the
    repository does not compose `SearchableRepository`. The absent
    contract here mirrors the absent tier there.
    """

    update_field = "variant"
    update_value = "Holofoil"

    @pytest.fixture
    def repo(self, print_repo):
        return print_repo

    @pytest.fixture
    def make_row(self, make_card, make_print):
        # A primary print's ID *is* its card's ID, so each row in a
        # multi-row assertion needs a card of its own.
        async def make(**overrides):
            owner = await make_card()
            return await make_print(card_id=owner.id, **overrides)
        return make

    @pytest.fixture
    def new_fields(self, card):
        def fields(**overrides) -> dict:
            return as_fields(build_print(card.id, **overrides))
        return fields

    @pytest.fixture
    def make_blocker(self, make_copy):
        async def blocker(row) -> None:
            await make_copy(row)
        return blocker

    @pytest.fixture
    async def related_row(self, print_):
        return print_


# ── Declarations ──────────────────────────────────────────────────────────────

async def test_print_declares_the_expected_tiers(
    print_repo: PrintRepository,
) -> None:
    assert print_repo.ENTITY == "print"
    assert print_repo.RESTRICTED_BY == "copies"
    assert print_repo.ORDER_BY == ()


async def test_prints_are_soft_deletable_but_not_searchable(
    print_repo: PrintRepository,
) -> None:
    # The point of making SearchableRepository a sibling of
    # SoftDeleteRepository rather than its parent: this repository gets
    # one trait without the other, and `search` genuinely does not exist
    # on it rather than existing and misbehaving.
    assert not isinstance(print_repo, SearchableRepository)
    assert not hasattr(print_repo, "search")
    assert not hasattr(print_repo, "SEARCH_FIELDS")

    assert hasattr(print_repo, "soft_delete")
    assert hasattr(print_repo, "restore")


# ── Primary Prints ────────────────────────────────────────────────────────────

async def test_a_prints_id_defaults_to_its_cards_id(
    card,
    make_print,
) -> None:
    # Primary-print uniqueness is structural: the ID is the primary key
    # and it equals the card's ID, so a card can never have two.
    row = await make_print(card_id=card.id)

    assert row.id == card.id
    assert row.variant is None


async def test_get_primary_returns_the_unsuffixed_print(
    print_repo: PrintRepository,
    card,
    make_print,
) -> None:
    primary = await make_print(card_id=card.id)
    await make_print(card_id=card.id, variant="Holofoil")

    found = await print_repo.get_primary(card.id)

    assert found is not None
    assert found.id == primary.id
    assert found.variant is None


async def test_get_primary_returns_none_when_the_card_has_only_variants(
    print_repo: PrintRepository,
    card,
    make_print,
) -> None:
    await make_print(card_id=card.id, variant="Holofoil")

    assert await print_repo.get_primary(card.id) is None


async def test_get_primary_ignores_soft_deleted_prints(
    print_repo: PrintRepository,
    card,
    make_print,
) -> None:
    primary = await make_print(card_id=card.id)
    await print_repo.soft_delete(primary.id)

    assert await print_repo.get_primary(card.id) is None


async def test_get_all_primary_excludes_variants(
    print_repo: PrintRepository,
    make_card,
    make_print,
) -> None:
    first, second = await make_card(), await make_card()
    primary_a = await make_print(card_id=first.id)
    primary_b = await make_print(card_id=second.id)
    await make_print(card_id=first.id, variant="Holofoil")

    result = await print_repo.get_all_primary()

    assert ids(result) == {primary_a.id, primary_b.id}


async def test_get_all_primary_excludes_soft_deleted_prints(
    print_repo: PrintRepository,
    card,
    make_print,
) -> None:
    primary = await make_print(card_id=card.id)
    await print_repo.soft_delete(primary.id)

    assert await print_repo.get_all_primary() == []


# ── Variants ──────────────────────────────────────────────────────────────────

async def test_a_card_can_hold_several_variant_prints(
    print_repo: PrintRepository,
    card,
    make_print,
) -> None:
    primary  = await make_print(card_id=card.id)
    holo     = await make_print(card_id=card.id, variant="Holofoil")
    first_ed = await make_print(card_id=card.id, variant="1st Edition")

    result = await print_repo.get_by_card(card.id)

    assert ids(result) == {primary.id, holo.id, first_ed.id}


async def test_get_by_card_returns_only_that_cards_prints(
    print_repo: PrintRepository,
    make_card,
    make_print,
) -> None:
    mine, theirs = await make_card(), await make_card()
    ours = await make_print(card_id=mine.id)
    await make_print(card_id=theirs.id)

    assert ids(await print_repo.get_by_card(mine.id)) == {ours.id}


async def test_get_by_card_excludes_soft_deleted_prints(
    print_repo: PrintRepository,
    card,
    make_print,
) -> None:
    kept    = await make_print(card_id=card.id)
    removed = await make_print(card_id=card.id, variant="Holofoil")
    await print_repo.soft_delete(removed.id)

    assert ids(await print_repo.get_by_card(card.id)) == {kept.id}


async def test_get_by_card_returns_empty_for_an_unknown_card(
    print_repo: PrintRepository,
    print_,
) -> None:
    assert await print_repo.get_by_card("does-not-exist") == []


async def test_get_by_variant_returns_only_that_variant(
    print_repo: PrintRepository,
    card,
    make_print,
) -> None:
    holo = await make_print(card_id=card.id, variant="Holofoil")
    await make_print(card_id=card.id, variant="1st Edition")

    assert ids(await print_repo.get_by_variant("Holofoil")) == {holo.id}


async def test_get_by_variant_spans_cards(
    print_repo: PrintRepository,
    make_card,
    make_print,
) -> None:
    first, second = await make_card(), await make_card()
    holo_a = await make_print(card_id=first.id,  variant="Holofoil")
    holo_b = await make_print(card_id=second.id, variant="Holofoil")

    result = await print_repo.get_by_variant("Holofoil")

    assert ids(result) == {holo_a.id, holo_b.id}


async def test_get_by_variant_none_returns_the_primary_prints(
    print_repo: PrintRepository,
    card,
    make_print,
) -> None:
    # `variant == None` compiles to IS NULL, so passing None is another
    # way of spelling get_all_primary().
    primary = await make_print(card_id=card.id)
    await make_print(card_id=card.id, variant="Holofoil")

    assert ids(await print_repo.get_by_variant(None)) == {primary.id}


# ── Flags ─────────────────────────────────────────────────────────────────────

async def test_get_by_flags_matches_any_overlapping_bit(
    print_repo: PrintRepository,
    card,
    make_print,
) -> None:
    # The filter is `flags & query != 0` — a print carrying PROMO|CHASE
    # must come back when asked for either bit alone.
    multi = await make_print(
        card_id=card.id,
        variant="Promo",
        flags=PrintFlags.PROMO | PrintFlags.CHASE,
    )
    await make_print(card_id=card.id, variant="Error", flags=PrintFlags.ERROR)

    assert ids(await print_repo.get_by_flags(PrintFlags.CHASE)) == {multi.id}


async def test_get_by_flags_matches_a_combined_query(
    print_repo: PrintRepository,
    card,
    make_print,
) -> None:
    promo = await make_print(card_id=card.id, variant="A", flags=PrintFlags.PROMO)
    error = await make_print(card_id=card.id, variant="B", flags=PrintFlags.ERROR)
    await make_print(card_id=card.id, variant="C", flags=PrintFlags.CHASE)

    result = await print_repo.get_by_flags(PrintFlags.PROMO | PrintFlags.ERROR)

    assert ids(result) == {promo.id, error.id}


async def test_get_by_flags_never_matches_the_none_flag(
    print_repo: PrintRepository,
    card,
    make_print,
) -> None:
    # NONE is zero, so `flags & NONE != 0` can never hold — including
    # for prints whose own flags are NONE.
    await make_print(card_id=card.id, flags=PrintFlags.NONE)

    assert await print_repo.get_by_flags(PrintFlags.NONE) == []


async def test_get_by_flags_excludes_soft_deleted_prints(
    print_repo: PrintRepository,
    card,
    make_print,
) -> None:
    removed = await make_print(card_id=card.id, flags=PrintFlags.PROMO)
    await print_repo.soft_delete(removed.id)

    assert await print_repo.get_by_flags(PrintFlags.PROMO) == []


# ── Counts ────────────────────────────────────────────────────────────────────

async def test_count_by_card_counts_only_that_cards_prints(
    print_repo: PrintRepository,
    make_card,
    make_print,
) -> None:
    mine, theirs = await make_card(), await make_card()
    await make_print(card_id=mine.id)
    await make_print(card_id=mine.id, variant="Holofoil")
    await make_print(card_id=theirs.id)

    assert await print_repo.count_by_card(mine.id) == 2


async def test_count_by_card_excludes_soft_deleted_prints(
    print_repo: PrintRepository,
    card,
    make_print,
) -> None:
    await make_print(card_id=card.id)
    removed = await make_print(card_id=card.id, variant="Holofoil")
    await print_repo.soft_delete(removed.id)

    assert await print_repo.count_by_card(card.id) == 1


async def test_count_by_variant_counts_only_that_variant(
    print_repo: PrintRepository,
    card,
    make_print,
) -> None:
    await make_print(card_id=card.id, variant="Holofoil")
    await make_print(card_id=card.id, variant="1st Edition")

    assert await print_repo.count_by_variant("Holofoil") == 1


async def test_count_by_variant_none_counts_the_primary_prints(
    print_repo: PrintRepository,
    card,
    make_print,
) -> None:
    await make_print(card_id=card.id)
    await make_print(card_id=card.id, variant="Holofoil")

    assert await print_repo.count_by_variant(None) == 1


async def test_count_by_flags_counts_overlapping_bits(
    print_repo: PrintRepository,
    card,
    make_print,
) -> None:
    await make_print(
        card_id=card.id,
        variant="A",
        flags=PrintFlags.PROMO | PrintFlags.CHASE,
    )
    await make_print(card_id=card.id, variant="B", flags=PrintFlags.ERROR)

    assert await print_repo.count_by_flags(PrintFlags.CHASE) == 1


async def test_count_by_flags_excludes_soft_deleted_prints(
    print_repo: PrintRepository,
    card,
    make_print,
) -> None:
    removed = await make_print(card_id=card.id, flags=PrintFlags.PROMO)
    await print_repo.soft_delete(removed.id)

    assert await print_repo.count_by_flags(PrintFlags.PROMO) == 0


# ── Protected Delete ──────────────────────────────────────────────────────────

async def test_delete_succeeds_once_the_copies_are_gone(
    print_repo: PrintRepository,
    session,
    card,
    make_print,
    make_copy,
) -> None:
    row = await make_print(card_id=card.id)
    copy = await make_copy(row)

    await session.delete(copy)
    await session.flush()
    await print_repo.delete(row.id)

    assert await print_repo.get(row.id) is None


async def test_a_soft_deleted_print_still_holds_its_copies(
    print_repo: PrintRepository,
    card,
    make_print,
    make_copy,
) -> None:
    # Soft-deleting a print hides it from the catalog but must not
    # orphan the copies players already own — the row, and its foreign
    # keys, stay put.
    row = await make_print(card_id=card.id)
    await make_copy(row)

    await print_repo.soft_delete(row.id)

    with pytest.raises(DeleteRestrictedError):
        await print_repo.delete(row.id)


# ── Card Interaction ──────────────────────────────────────────────────────────

async def test_a_soft_deleted_card_keeps_its_prints_visible(
    print_repo: PrintRepository,
    card_repo: CardRepository,
    card,
    make_print,
) -> None:
    # The two soft-delete flags are independent: PrintRepository's
    # _scope() names PrintRow.deleted_at alone and never joins to the
    # card. Worth pinning, because the alternative is a plausible
    # reading of the design.
    row = await make_print(card_id=card.id)

    await card_repo.soft_delete(card.id)

    assert await print_repo.get(row.id) is not None
