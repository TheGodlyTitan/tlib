from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import datetime
import uuid

import pytest

from lib.short_code import ShortCode
from lib.enums import (
    CopySource,
    CopyState,
    CopyGrade,
)

from ..helpers import as_fields, ids
from ..factories import build_copy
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
    from database.repositories.content import CopyRepository


# `obtained_at` carries a server default and is unset on an unpersisted
# instance, so it has to be dropped rather than round-tripped as NULL.
UNSET = {"obtained_at"}


# ── Lifecycle ─────────────────────────────────────────────────────────────────

class TestCopyLifecycle(
    CreateContract,
    ReadContract,
    UpdateContract,
    SoftDeleteContract,
    HardDeleteContract,
    CountContract,
    RelationContract,
):
    """
    CopyRepository against the shared repository contracts.

    No `SearchContract` — a copy has no searchable text of its own, so
    the repository does not compose `SearchableRepository`.
    """

    # CardCopy.id is a UUID, not a string.
    missing_id = uuid.uuid4()

    update_field = "state"
    update_value = CopyState.TRADING

    @pytest.fixture
    def repo(self, copy_repo):
        return copy_repo

    @pytest.fixture
    def make_row(self, print_, make_copy):
        # A fresh player per copy, so the (player_id, tag) unique
        # constraint can't collide across rows in one test.
        async def make(**overrides):
            return await make_copy(print_, **overrides)
        return make

    @pytest.fixture
    def new_fields(self, print_, player):
        def fields(**overrides) -> dict:
            row = build_copy(print_.id, print_.card_id, player.id, **overrides)
            return as_fields(row, exclude=UNSET)
        return fields

    @pytest.fixture
    def make_blocker(self):
        # Nothing holds a RESTRICT against a copy — RESTRICTED_BY is None.
        return None

    @pytest.fixture
    async def related_row(self, print_, make_copy):
        return await make_copy(print_)


# ── Declarations ──────────────────────────────────────────────────────────────

async def test_copy_declares_the_expected_tiers(copy_repo: CopyRepository) -> None:
    assert copy_repo.ENTITY == "copy"
    assert copy_repo.RESTRICTED_BY is None
    assert copy_repo.ORDER_BY == ("obtained_at",)
    assert not hasattr(copy_repo, "search")


# ── Issue [Sequence] ──────────────────────────────────────────────────────────

async def test_issue_assigns_the_first_sequence_number(
    copy_repo: CopyRepository,
    print_,
    player,
) -> None:
    copy = await copy_repo.issue(
        player_id = player.id,
        print_id  = print_.id,
        card_id   = print_.card_id,
        source    = CopySource.DRAWN,
    )

    assert copy.print_sequence == 1


async def test_issue_increments_the_sequence_per_print(
    copy_repo: CopyRepository,
    print_,
    player,
) -> None:
    first  = await copy_repo.issue(player_id=player.id, print_id=print_.id,
                                  card_id=print_.card_id, source=CopySource.DRAWN)
    second = await copy_repo.issue(player_id=player.id, print_id=print_.id,
                                  card_id=print_.card_id, source=CopySource.DRAWN)

    assert (first.print_sequence, second.print_sequence) == (1, 2)


async def test_the_sequence_is_global_not_per_player(
    copy_repo: CopyRepository,
    print_,
    make_player,
) -> None:
    # "the 3rd Charizard ever pulled" is a global claim — two players
    # drawing the same print must not both get sequence 1.
    one, two = await make_player(), await make_player()

    first  = await copy_repo.issue(player_id=one.id, print_id=print_.id,
                                  card_id=print_.card_id, source=CopySource.DRAWN)
    second = await copy_repo.issue(player_id=two.id, print_id=print_.id,
                                  card_id=print_.card_id, source=CopySource.DRAWN)

    assert (first.print_sequence, second.print_sequence) == (1, 2)


async def test_sequences_are_independent_between_prints(
    copy_repo: CopyRepository,
    card,
    make_print,
    player,
) -> None:
    primary = await make_print(card_id=card.id)
    variant = await make_print(card_id=card.id, variant="Holofoil")

    a = await copy_repo.issue(player_id=player.id, print_id=primary.id,
                             card_id=card.id, source=CopySource.DRAWN)
    b = await copy_repo.issue(player_id=player.id, print_id=variant.id,
                             card_id=card.id, source=CopySource.DRAWN)

    assert (a.print_sequence, b.print_sequence) == (1, 1)


async def test_a_deleted_copy_does_not_free_its_sequence_number(
    copy_repo: CopyRepository,
    print_,
    player,
) -> None:
    # PrintSequence is never decremented — no two copies of a print may
    # ever share a number, even after one is destroyed.
    first = await copy_repo.issue(player_id=player.id, print_id=print_.id,
                                 card_id=print_.card_id, source=CopySource.DRAWN)
    await copy_repo.delete(first.id)

    second = await copy_repo.issue(player_id=player.id, print_id=print_.id,
                                  card_id=print_.card_id, source=CopySource.DRAWN)

    assert second.print_sequence == 2


# ── Issue [Tag] ───────────────────────────────────────────────────────────────

async def test_issue_assigns_a_tag(
    copy_repo: CopyRepository,
    print_,
    player,
) -> None:
    copy = await copy_repo.issue(player_id=player.id, print_id=print_.id,
                                card_id=print_.card_id, source=CopySource.DRAWN)

    assert copy.tag
    assert len(copy.tag) == ShortCode.LENGTH


async def test_tags_are_unique_within_a_player(
    copy_repo: CopyRepository,
    print_,
    player,
) -> None:
    copies = [
        await copy_repo.issue(player_id=player.id, print_id=print_.id,
                              card_id=print_.card_id, source=CopySource.DRAWN)
        for _ in range(5)
    ]

    assert len({copy.tag for copy in copies}) == 5


async def test_tag_allocation_avoids_a_soft_deleted_copys_tag(
    copy_repo: CopyRepository,
    monkeypatch,
    print_,
    player,
) -> None:
    # uq_copy_player_tag is a plain UNIQUE constraint — it does not care
    # that a row is soft-deleted. A collision check scoped to active
    # copies alone would hand back a tag the insert then rejects.
    first = await copy_repo.issue(player_id=player.id, print_id=print_.id,
                                 card_id=print_.card_id, source=CopySource.DRAWN)
    await copy_repo.soft_delete(first.id)

    # Force the first random draw to return the retired tag, so the
    # collision path runs; the second draw succeeds.
    draws = iter([first.tag, "ZZZZZ"])
    monkeypatch.setattr(
        ShortCode, "generate",
        classmethod(lambda cls: ShortCode(next(draws))),
    )

    second = await copy_repo.issue(player_id=player.id, print_id=print_.id,
                                  card_id=print_.card_id, source=CopySource.DRAWN)

    assert second.tag != first.tag


async def test_two_players_may_hold_the_same_tag(
    copy_repo: CopyRepository,
    session,
    print_,
    make_player,
) -> None:
    # Tags are player-scoped, which is why get_by_tag needs both.
    one, two = await make_player(), await make_player()

    a = await copy_repo.create(**as_fields(
        build_copy(print_.id, print_.card_id, one.id, tag="SHARE"), exclude=UNSET))
    b = await copy_repo.create(**as_fields(
        build_copy(print_.id, print_.card_id, two.id, tag="SHARE"), exclude=UNSET))

    assert a.tag == b.tag == "SHARE"


# ── Retrieve [Tag] ────────────────────────────────────────────────────────────

async def test_get_by_tag_returns_the_owners_copy(
    copy_repo: CopyRepository,
    print_,
    player,
) -> None:
    copy = await copy_repo.issue(player_id=player.id, print_id=print_.id,
                                card_id=print_.card_id, source=CopySource.DRAWN)

    found = await copy_repo.get_by_tag(player.id, copy.tag)

    assert found is not None
    assert found.id == copy.id


async def test_get_by_tag_is_scoped_to_the_player(
    copy_repo: CopyRepository,
    print_,
    player,
    make_player,
) -> None:
    other = await make_player()
    copy = await copy_repo.issue(player_id=player.id, print_id=print_.id,
                                card_id=print_.card_id, source=CopySource.DRAWN)

    assert await copy_repo.get_by_tag(other.id, copy.tag) is None


async def test_get_by_tag_ignores_soft_deleted_copies(
    copy_repo: CopyRepository,
    print_,
    player,
) -> None:
    copy = await copy_repo.issue(player_id=player.id, print_id=print_.id,
                                card_id=print_.card_id, source=CopySource.DRAWN)
    await copy_repo.soft_delete(copy.id)

    assert await copy_repo.get_by_tag(player.id, copy.tag) is None


# ── Retrieve [Ownership] ──────────────────────────────────────────────────────

async def test_get_by_player_returns_only_that_players_copies(
    copy_repo: CopyRepository,
    print_,
    make_copy,
    make_player,
) -> None:
    mine   = await make_player()
    theirs = await make_player()
    ours = await make_copy(print_, player_id=mine.id)
    await make_copy(print_, player_id=theirs.id)

    assert ids(await copy_repo.get_by_player(mine.id)) == {ours.id}


async def test_get_by_player_excludes_soft_deleted_copies(
    copy_repo: CopyRepository,
    print_,
    make_copy,
    player,
) -> None:
    kept    = await make_copy(print_, player_id=player.id)
    removed = await make_copy(print_, player_id=player.id)
    await copy_repo.soft_delete(removed.id)

    assert ids(await copy_repo.get_by_player(player.id)) == {kept.id}


async def test_get_by_print_spans_players_by_default(
    copy_repo: CopyRepository,
    print_,
    make_copy,
    make_player,
) -> None:
    one, two = await make_player(), await make_player()
    a = await make_copy(print_, player_id=one.id)
    b = await make_copy(print_, player_id=two.id)

    assert ids(await copy_repo.get_by_print(print_.id)) == {a.id, b.id}


async def test_get_by_print_can_be_scoped_to_one_player(
    copy_repo: CopyRepository,
    print_,
    make_copy,
    make_player,
) -> None:
    one, two = await make_player(), await make_player()
    mine = await make_copy(print_, player_id=one.id)
    await make_copy(print_, player_id=two.id)

    result = await copy_repo.get_by_print(print_.id, player_id=one.id)

    assert ids(result) == {mine.id}


async def test_get_by_card_spans_every_print_of_that_card(
    copy_repo: CopyRepository,
    card,
    make_print,
    make_copy,
    player,
) -> None:
    primary = await make_print(card_id=card.id)
    variant = await make_print(card_id=card.id, variant="Holofoil")
    a = await make_copy(primary, player_id=player.id)
    b = await make_copy(variant, player_id=player.id)

    assert ids(await copy_repo.get_by_card(card.id)) == {a.id, b.id}


async def test_get_by_card_can_be_scoped_to_one_player(
    copy_repo: CopyRepository,
    print_,
    make_copy,
    make_player,
) -> None:
    one, two = await make_player(), await make_player()
    mine = await make_copy(print_, player_id=one.id)
    await make_copy(print_, player_id=two.id)

    result = await copy_repo.get_by_card(print_.card_id, player_id=one.id)

    assert ids(result) == {mine.id}


# ── Retrieve [Source] ─────────────────────────────────────────────────────────

async def test_reads_can_filter_by_source(
    copy_repo: CopyRepository,
    print_,
    make_copy,
    player,
) -> None:
    drawn  = await make_copy(print_, player_id=player.id, source=CopySource.DRAWN)
    await make_copy(print_, player_id=player.id, source=CopySource.PURCHASED)

    result = await copy_repo.get_by_player(player.id, source=CopySource.DRAWN)

    assert ids(result) == {drawn.id}


# ── Retrieve [Chronology] ─────────────────────────────────────────────────────

async def test_get_by_player_is_ordered_oldest_first(
    copy_repo: CopyRepository,
    print_,
    make_copy,
    player,
) -> None:
    late  = await make_copy(print_, player_id=player.id,
                            obtained_at=datetime(2024, 6, 1))
    early = await make_copy(print_, player_id=player.id,
                            obtained_at=datetime(2020, 1, 1))

    result = await copy_repo.get_by_player(player.id)

    assert [row.id for row in result] == [early.id, late.id]


async def test_get_newest_returns_the_most_recent_copy(
    copy_repo: CopyRepository,
    print_,
    make_copy,
    player,
) -> None:
    await make_copy(print_, player_id=player.id, obtained_at=datetime(2020, 1, 1))
    late = await make_copy(print_, player_id=player.id,
                           obtained_at=datetime(2024, 6, 1))

    found = await copy_repo.get_newest(player.id)

    assert found is not None and found.id == late.id


async def test_get_oldest_returns_the_longest_held_copy(
    copy_repo: CopyRepository,
    print_,
    make_copy,
    player,
) -> None:
    early = await make_copy(print_, player_id=player.id,
                            obtained_at=datetime(2020, 1, 1))
    await make_copy(print_, player_id=player.id, obtained_at=datetime(2024, 6, 1))

    found = await copy_repo.get_oldest(player.id)

    assert found is not None and found.id == early.id


@pytest.mark.parametrize("method", ["get_newest", "get_oldest"])
async def test_newest_and_oldest_return_none_for_an_empty_collection(
    copy_repo: CopyRepository,
    player,
    method,
) -> None:
    assert await getattr(copy_repo, method)(player.id) is None


@pytest.mark.parametrize("method", ["get_newest", "get_oldest"])
async def test_newest_and_oldest_ignore_soft_deleted_copies(
    copy_repo: CopyRepository,
    print_,
    make_copy,
    player,
    method,
) -> None:
    copy = await make_copy(print_, player_id=player.id)
    await copy_repo.soft_delete(copy.id)

    assert await getattr(copy_repo, method)(player.id) is None


# ── Retrieve [Grading] ────────────────────────────────────────────────────────

async def test_get_graded_returns_only_graded_copies(
    copy_repo: CopyRepository,
    print_,
    make_copy,
    player,
) -> None:
    graded = await make_copy(print_, player_id=player.id, grade=CopyGrade.MINT)
    await make_copy(print_, player_id=player.id)

    assert ids(await copy_repo.get_graded(player_id=player.id)) == {graded.id}


async def test_get_graded_can_narrow_to_one_grade(
    copy_repo: CopyRepository,
    print_,
    make_copy,
    player,
) -> None:
    mint = await make_copy(print_, player_id=player.id, grade=CopyGrade.MINT)
    await make_copy(print_, player_id=player.id, grade=CopyGrade.GOOD)

    result = await copy_repo.get_graded(player_id=player.id, grade=CopyGrade.MINT)

    assert ids(result) == {mint.id}


async def test_get_graded_spans_players_without_a_player_id(
    copy_repo: CopyRepository,
    print_,
    make_copy,
    make_player,
) -> None:
    one, two = await make_player(), await make_player()
    a = await make_copy(print_, player_id=one.id, grade=CopyGrade.MINT)
    b = await make_copy(print_, player_id=two.id, grade=CopyGrade.GOOD)

    assert ids(await copy_repo.get_graded()) == {a.id, b.id}


# ── Retrieve [Deleted] ────────────────────────────────────────────────────────

async def test_get_deleted_by_player_returns_only_that_players_deleted_copies(
    copy_repo: CopyRepository,
    print_,
    make_copy,
    make_player,
) -> None:
    mine   = await make_player()
    theirs = await make_player()
    removed = await make_copy(print_, player_id=mine.id)
    kept    = await make_copy(print_, player_id=mine.id)
    other   = await make_copy(print_, player_id=theirs.id)
    await copy_repo.soft_delete(removed.id)
    await copy_repo.soft_delete(other.id)

    result = await copy_repo.get_deleted_by_player(mine.id)

    assert ids(result) == {removed.id}
    assert kept.id not in ids(result)


# ── Tags ──────────────────────────────────────────────────────────────────────

async def test_get_tags_returns_the_players_active_tags(
    copy_repo: CopyRepository,
    print_,
    make_copy,
    player,
) -> None:
    first  = await make_copy(print_, player_id=player.id, tag="AAAAA")
    second = await make_copy(print_, player_id=player.id, tag="BBBBB")

    assert await copy_repo.get_tags(player.id) == {first.tag, second.tag}


async def test_get_tags_excludes_soft_deleted_copies(
    copy_repo: CopyRepository,
    print_,
    make_copy,
    player,
) -> None:
    kept    = await make_copy(print_, player_id=player.id, tag="AAAAA")
    removed = await make_copy(print_, player_id=player.id, tag="BBBBB")
    await copy_repo.soft_delete(removed.id)

    assert await copy_repo.get_tags(player.id) == {kept.tag}


async def test_tags_in_use_includes_soft_deleted_copies(
    copy_repo: CopyRepository,
    print_,
    make_copy,
    player,
) -> None:
    # The private counterpart to get_tags — what tag allocation checks
    # against, and the reason the two are separate methods.
    kept    = await make_copy(print_, player_id=player.id, tag="AAAAA")
    removed = await make_copy(print_, player_id=player.id, tag="BBBBB")
    await copy_repo.soft_delete(removed.id)

    assert await copy_repo._tags_in_use(player.id) == {kept.tag, removed.tag}


async def test_get_tags_is_scoped_to_the_player(
    copy_repo: CopyRepository,
    print_,
    make_copy,
    make_player,
) -> None:
    one, two = await make_player(), await make_player()
    await make_copy(print_, player_id=one.id, tag="AAAAA")
    await make_copy(print_, player_id=two.id, tag="BBBBB")

    assert await copy_repo.get_tags(one.id) == {"AAAAA"}


# ── Counts ────────────────────────────────────────────────────────────────────

async def test_count_by_player_counts_only_that_players_copies(
    copy_repo: CopyRepository,
    print_,
    make_copy,
    make_player,
) -> None:
    mine, theirs = await make_player(), await make_player()
    await make_copy(print_, player_id=mine.id)
    await make_copy(print_, player_id=mine.id)
    await make_copy(print_, player_id=theirs.id)

    assert await copy_repo.count_by_player(mine.id) == 2


async def test_count_by_player_excludes_soft_deleted_copies(
    copy_repo: CopyRepository,
    print_,
    make_copy,
    player,
) -> None:
    await make_copy(print_, player_id=player.id)
    removed = await make_copy(print_, player_id=player.id)
    await copy_repo.soft_delete(removed.id)

    assert await copy_repo.count_by_player(player.id) == 1


async def test_count_by_player_can_filter_by_source(
    copy_repo: CopyRepository,
    print_,
    make_copy,
    player,
) -> None:
    await make_copy(print_, player_id=player.id, source=CopySource.DRAWN)
    await make_copy(print_, player_id=player.id, source=CopySource.PURCHASED)

    assert await copy_repo.count_by_player(player.id, source=CopySource.DRAWN) == 1


async def test_count_by_print_spans_players_by_default(
    copy_repo: CopyRepository,
    print_,
    make_copy,
    make_player,
) -> None:
    one, two = await make_player(), await make_player()
    await make_copy(print_, player_id=one.id)
    await make_copy(print_, player_id=two.id)

    assert await copy_repo.count_by_print(print_.id) == 2


async def test_count_by_print_can_be_scoped_to_one_player(
    copy_repo: CopyRepository,
    print_,
    make_copy,
    make_player,
) -> None:
    one, two = await make_player(), await make_player()
    await make_copy(print_, player_id=one.id)
    await make_copy(print_, player_id=two.id)

    assert await copy_repo.count_by_print(print_.id, player_id=one.id) == 1


async def test_count_by_card_spans_every_print_of_that_card(
    copy_repo: CopyRepository,
    card,
    make_print,
    make_copy,
    player,
) -> None:
    primary = await make_print(card_id=card.id)
    variant = await make_print(card_id=card.id, variant="Holofoil")
    await make_copy(primary, player_id=player.id)
    await make_copy(variant, player_id=player.id)

    assert await copy_repo.count_by_card(card.id) == 2


async def test_count_graded_counts_only_graded_copies(
    copy_repo: CopyRepository,
    print_,
    make_copy,
    player,
) -> None:
    await make_copy(print_, player_id=player.id, grade=CopyGrade.MINT)
    await make_copy(print_, player_id=player.id)

    assert await copy_repo.count_graded(player_id=player.id) == 1


async def test_count_graded_can_narrow_to_one_grade(
    copy_repo: CopyRepository,
    print_,
    make_copy,
    player,
) -> None:
    await make_copy(print_, player_id=player.id, grade=CopyGrade.MINT)
    await make_copy(print_, player_id=player.id, grade=CopyGrade.GOOD)

    assert await copy_repo.count_graded(player_id=player.id,
                                        grade=CopyGrade.MINT) == 1


async def test_count_distinct_cards_counts_cards_not_copies(
    copy_repo:  CopyRepository,
    print_,
    make_copy,
    player,
) -> None:
    await make_copy(print_, player_id=player.id)
    await make_copy(print_, player_id=player.id)

    assert await copy_repo.count_by_player(player.id) == 2
    assert await copy_repo.count_distinct_cards(player.id) == 1


async def test_count_distinct_cards_counts_each_card_a_player_covers(
    copy_repo:  CopyRepository,
    print_,
    make_card,
    make_print,
    make_copy,
    player,
) -> None:
    second = await make_print(card_id=(await make_card()).id)
    await make_copy(print_, player_id=player.id)
    await make_copy(second, player_id=player.id)

    assert await copy_repo.count_distinct_cards(player.id) == 2


async def test_count_distinct_cards_excludes_soft_deleted_copies(
    copy_repo:  CopyRepository,
    print_,
    make_copy,
    player,
) -> None:
    """
    The scope the inherited reads apply has to reach a hand-built query.

    `count_distinct_cards` writes its own `select` rather than going
    through `_count`, which is where every other count picks up
    `_scope()`. Passing it on by hand is easy to forget, and a
    completion figure that counted cards a player no longer owns would
    be wrong in the direction nobody reports.
    """
    removed = await make_copy(print_, player_id=player.id)
    await copy_repo.soft_delete(removed.id)

    assert await copy_repo.count_distinct_cards(player.id) == 0


async def test_count_distinct_cards_counts_only_that_players_copies(
    copy_repo:  CopyRepository,
    print_,
    make_copy,
    make_player,
) -> None:
    mine, theirs = await make_player(), await make_player()
    await make_copy(print_, player_id=mine.id)
    await make_copy(print_, player_id=theirs.id)

    assert await copy_repo.count_distinct_cards(theirs.id) == 1


# ── Counts [Grouped] ──────────────────────────────────────────────────────────

async def test_counts_by_print_groups_a_players_copies_by_print(
    copy_repo:  CopyRepository,
    print_,
    make_print,
    make_copy,
    player,
) -> None:
    variant = await make_print(card_id=print_.card_id, variant="Holofoil")
    await make_copy(print_, player_id=player.id)
    await make_copy(print_, player_id=player.id)
    await make_copy(variant, player_id=player.id)

    counts = await copy_repo.counts_by_print(player.id)

    assert counts == {print_.id: 2, variant.id: 1}


async def test_counts_by_print_is_empty_for_a_player_holding_nothing(
    copy_repo: CopyRepository,
    player,
) -> None:
    assert await copy_repo.counts_by_print(player.id) == {}


async def test_counts_by_print_omits_prints_the_player_does_not_hold(
    copy_repo: CopyRepository,
    print_,
    make_print,
    make_copy,
    player,
) -> None:
    """
    A print held zero times is absent rather than present at zero.

    The binder renders an unheld print at zero on a card page, and it
    derives that from the card's prints in the catalog rather than from
    this mapping. A mapping that invented zero rows would make the two
    sources disagree on what "held" means.
    """
    unheld = await make_print(card_id=print_.card_id, variant="Holofoil")
    await make_copy(print_, player_id=player.id)

    counts = await copy_repo.counts_by_print(player.id)

    assert unheld.id not in counts


async def test_counts_by_print_counts_only_that_players_copies(
    copy_repo: CopyRepository,
    print_,
    make_copy,
    make_player,
) -> None:
    mine, theirs = await make_player(), await make_player()
    await make_copy(print_, player_id=mine.id)
    await make_copy(print_, player_id=theirs.id)
    await make_copy(print_, player_id=theirs.id)

    assert await copy_repo.counts_by_print(mine.id) == {print_.id: 1}


async def test_counts_by_print_excludes_soft_deleted_copies(
    copy_repo: CopyRepository,
    print_,
    make_copy,
    player,
) -> None:
    """
    The scope the inherited reads apply has to reach a hand-built query.

    `counts_by_print` writes its own `select` rather than going through
    `_count`, which is where every other count picks up `_scope()`.
    `count_distinct_cards` has the same exposure and the same test
    below it, because a binder counting copies a player no longer owns
    would be wrong in the direction nobody reports.
    """
    removed = await make_copy(print_, player_id=player.id)
    await make_copy(print_, player_id=player.id)
    await copy_repo.soft_delete(removed.id)

    assert await copy_repo.counts_by_print(player.id) == {print_.id: 1}


async def test_counts_by_print_counts_every_lifecycle_state(
    copy_repo: CopyRepository,
    print_,
    make_copy,
    player,
) -> None:
    """
    A copy locked by another feature is still owned.

    The binder represents what a player holds, so a copy committed to a
    trade or listed on the market counts exactly as an available one
    does. Nothing here filters on `state`, and this pins that.
    """
    await make_copy(print_, player_id=player.id, state=CopyState.AVAILABLE)
    await make_copy(print_, player_id=player.id, state=CopyState.TRADING)
    await make_copy(print_, player_id=player.id, state=CopyState.LISTED)

    assert await copy_repo.counts_by_print(player.id) == {print_.id: 3}
