from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import timedelta, datetime, UTC

import pytest

from database.repositories.repository import CrudRepository
from database.models import GradingSubmission
from lib.enums import GradingStatus

if TYPE_CHECKING:
    from database.models import (
        PrintRow,
        CardCopy,
        Player,
    )
    from database.repositories import GradingRepository
    from ..conftest import Make


# ── Tiers ─────────────────────────────────────────────────────────────────────

def test_grading_repository_declares_the_expected_tiers(
    grading_repo: GradingRepository,
) -> None:
    assert isinstance(grading_repo, CrudRepository)
    assert grading_repo.MODEL is GradingSubmission
    assert grading_repo.ORDER_BY   == ("id",)
    assert grading_repo.ORDER_DESC is False


# ── Live Reads ────────────────────────────────────────────────────────────────

async def test_get_live_returns_only_submitted_rows(
    grading_repo:    GradingRepository,
    make_copy:       Make[CardCopy],
    make_submission: Make[GradingSubmission],
    print_:          PrintRow,
) -> None:
    live = await make_submission(await make_copy(print_))
    await make_submission(
        await make_copy(print_),
        status = GradingStatus.CLAIMED,
    )
    await make_submission(
        await make_copy(print_),
        status = GradingStatus.CANCELLED,
    )

    rows = await grading_repo.get_live(live.player_id)

    assert [row.id for row in rows] == [live.id]


async def test_get_live_lists_a_finished_slot_it_has_not_claimed(
    grading_repo:    GradingRepository,
    make_copy:       Make[CardCopy],
    make_submission: Make[GradingSubmission],
    print_:          PrintRow,
) -> None:
    """
    A slot past `finishes_at` is still live.

    Completion is a comparison the service makes, not a status the
    database holds, so this read must not filter on the clock. One
    that did would empty a board the moment a card became ready.
    """
    finished = await make_submission(await make_copy(print_))

    rows = await grading_repo.get_live(finished.player_id)

    assert [row.id for row in rows] == [finished.id]


async def test_get_live_excludes_another_players_submissions(
    grading_repo:    GradingRepository,
    make_player:     Make[Player],
    make_copy:       Make[CardCopy],
    make_submission: Make[GradingSubmission],
    print_:          PrintRow,
) -> None:
    other = await make_player()
    mine  = await make_submission(await make_copy(print_))

    await make_submission(
        await make_copy(print_, player_id=other.id),
        player_id = other.id,
    )

    rows = await grading_repo.get_live(mine.player_id)

    assert [row.id for row in rows] == [mine.id]


async def test_get_live_returns_submissions_oldest_first(
    grading_repo:    GradingRepository,
    make_copy:       Make[CardCopy],
    make_submission: Make[GradingSubmission],
    print_:          PrintRow,
) -> None:
    first  = await make_submission(await make_copy(print_))
    second = await make_submission(await make_copy(print_))
    third  = await make_submission(await make_copy(print_))

    rows = await grading_repo.get_live(first.player_id)

    assert [row.id for row in rows] == [first.id, second.id, third.id]


async def test_get_live_returns_an_empty_list_for_no_submissions(
    grading_repo: GradingRepository,
    player:       Player,
) -> None:
    assert await grading_repo.get_live(player.id) == []


# ── Claim Reads ───────────────────────────────────────────────────────────────

async def test_get_claims_returns_only_claimed_rows(
    grading_repo:    GradingRepository,
    make_copy:       Make[CardCopy],
    make_submission: Make[GradingSubmission],
    print_:          PrintRow,
) -> None:
    """
    The one filter the player-facing history is allowed.

    A cancelled submission is a card that was never graded, and the
    grade it rolled is on the row. A read that returned it would make
    the number reachable by whatever rendered the list.
    """
    claimed = await make_submission(
        await make_copy(print_),
        status      = GradingStatus.CLAIMED,
        resolved_at = datetime.now(UTC),
    )
    await make_submission(await make_copy(print_))
    await make_submission(
        await make_copy(print_),
        status      = GradingStatus.CANCELLED,
        resolved_at = datetime.now(UTC),
    )

    rows = await grading_repo.get_claims(claimed.player_id)

    assert [row.id for row in rows] == [claimed.id]


async def test_get_claims_excludes_another_players_claims(
    grading_repo:    GradingRepository,
    make_player:     Make[Player],
    make_copy:       Make[CardCopy],
    make_submission: Make[GradingSubmission],
    print_:          PrintRow,
) -> None:
    other = await make_player()
    mine  = await make_submission(
        await make_copy(print_),
        status      = GradingStatus.CLAIMED,
        resolved_at = datetime.now(UTC),
    )

    await make_submission(
        await make_copy(print_, player_id=other.id),
        player_id   = other.id,
        status      = GradingStatus.CLAIMED,
        resolved_at = datetime.now(UTC),
    )

    rows = await grading_repo.get_claims(mine.player_id)

    assert [row.id for row in rows] == [mine.id]


async def test_get_claims_returns_the_newest_claim_first(
    grading_repo:    GradingRepository,
    make_copy:       Make[CardCopy],
    make_submission: Make[GradingSubmission],
    print_:          PrintRow,
) -> None:
    now   = datetime.now(UTC)
    old   = await make_submission(
        await make_copy(print_),
        status      = GradingStatus.CLAIMED,
        resolved_at = now - timedelta(days=2),
    )
    newer = await make_submission(
        await make_copy(print_),
        status      = GradingStatus.CLAIMED,
        resolved_at = now,
    )

    rows = await grading_repo.get_claims(old.player_id)

    assert [row.id for row in rows] == [newer.id, old.id]


async def test_get_claims_breaks_a_shared_timestamp_on_the_id(
    grading_repo:    GradingRepository,
    make_copy:       Make[CardCopy],
    make_submission: Make[GradingSubmission],
    print_:          PrintRow,
) -> None:
    """
    Two claims in one transaction share `resolved_at` to the
    microsecond but never an ID.

    Without the second ordering column the pair comes back in
    whatever order the database happens to produce, which is a page
    that reshuffles between two reads of the same log.
    """
    at    = datetime.now(UTC)
    first = await make_submission(
        await make_copy(print_),
        status      = GradingStatus.CLAIMED,
        resolved_at = at,
    )
    second = await make_submission(
        await make_copy(print_),
        status      = GradingStatus.CLAIMED,
        resolved_at = at,
    )

    rows = await grading_repo.get_claims(first.player_id)

    assert [row.id for row in rows] == [second.id, first.id]


async def test_get_claims_honours_the_limit_it_is_given(
    grading_repo:    GradingRepository,
    make_copy:       Make[CardCopy],
    make_submission: Make[GradingSubmission],
    print_:          PrintRow,
) -> None:
    now  = datetime.now(UTC)
    rows = [
        await make_submission(
            await make_copy(print_),
            status      = GradingStatus.CLAIMED,
            resolved_at = now - timedelta(minutes=index),
        )
        for index in range(4)
    ]

    capped = await grading_repo.get_claims(rows[0].player_id, limit=2)

    assert [row.id for row in capped] == [rows[0].id, rows[1].id]


async def test_get_claims_returns_an_empty_list_for_no_claims(
    grading_repo: GradingRepository,
    player:       Player,
) -> None:
    assert await grading_repo.get_claims(player.id) == []


# ── Single Reads ──────────────────────────────────────────────────────────────

async def test_get_submission_returns_the_players_own_row(
    grading_repo:    GradingRepository,
    make_copy:       Make[CardCopy],
    make_submission: Make[GradingSubmission],
    print_:          PrintRow,
) -> None:
    row = await make_submission(await make_copy(print_))

    found = await grading_repo.get_submission(row.player_id, row.id)

    assert found is not None
    assert found.id == row.id


async def test_get_submission_refuses_a_row_belonging_to_someone_else(
    grading_repo:    GradingRepository,
    make_player:     Make[Player],
    make_copy:       Make[CardCopy],
    make_submission: Make[GradingSubmission],
    print_:          PrintRow,
) -> None:
    """
    A submission ID is scoped by its owner, not merely compared to one.

    The ID autoincrements, so one player can reach another's by
    counting. The filter sits on the query, which is what keeps a
    refusal from needing to read the row it refuses.
    """
    owner     = await make_player()
    intruder  = await make_player()
    theirs    = await make_submission(
        await make_copy(print_, player_id=owner.id),
        player_id = owner.id,
    )

    assert await grading_repo.get_submission(owner.id, theirs.id) is not None
    assert await grading_repo.get_submission(intruder.id, theirs.id) is None


async def test_get_submission_narrows_to_one_status(
    grading_repo:    GradingRepository,
    make_copy:       Make[CardCopy],
    make_submission: Make[GradingSubmission],
    print_:          PrintRow,
) -> None:
    claimed = await make_submission(
        await make_copy(print_),
        status = GradingStatus.CLAIMED,
    )
    owner = claimed.player_id

    assert await grading_repo.get_submission(
        owner, claimed.id, status=GradingStatus.SUBMITTED,
    ) is None
    assert await grading_repo.get_submission(
        owner, claimed.id, status=GradingStatus.CLAIMED,
    ) is not None


async def test_get_submission_without_a_status_spans_every_state(
    grading_repo:    GradingRepository,
    make_copy:       Make[CardCopy],
    make_submission: Make[GradingSubmission],
    print_:          PrintRow,
) -> None:
    cancelled = await make_submission(
        await make_copy(print_),
        status = GradingStatus.CANCELLED,
    )

    found = await grading_repo.get_submission(
        cancelled.player_id, cancelled.id,
    )

    assert found is not None
    assert found.status is GradingStatus.CANCELLED


async def test_get_submission_returns_none_for_an_unknown_id(
    grading_repo: GradingRepository,
    player:       Player,
) -> None:
    assert await grading_repo.get_submission(player.id, 9_999) is None


# ── Resolution ────────────────────────────────────────────────────────────────

@pytest.mark.parametrize(
    "status",
    [GradingStatus.CLAIMED, GradingStatus.CANCELLED],
)
async def test_resolve_writes_the_status_and_stamps_the_time(
    grading_repo:    GradingRepository,
    make_copy:       Make[CardCopy],
    make_submission: Make[GradingSubmission],
    print_:          PrintRow,
    status:          GradingStatus,
) -> None:
    row = await make_submission(await make_copy(print_))
    assert row.resolved_at is None

    resolved = await grading_repo.resolve(row, status)

    assert resolved.status      is status
    assert resolved.resolved_at is not None


async def test_resolve_takes_a_submission_out_of_the_live_read(
    grading_repo:    GradingRepository,
    make_copy:       Make[CardCopy],
    make_submission: Make[GradingSubmission],
    print_:          PrintRow,
) -> None:
    row = await make_submission(await make_copy(print_))

    await grading_repo.resolve(row, GradingStatus.CLAIMED)

    assert await grading_repo.get_live(row.player_id) == []


async def test_resolve_keeps_the_rolled_grade_on_a_cancelled_row(
    grading_repo:    GradingRepository,
    make_copy:       Make[CardCopy],
    make_submission: Make[GradingSubmission],
    print_:          PrintRow,
) -> None:
    """
    A cancellation does not clear the grade it gave up.

    Nothing renders a cancelled row, so the number stays where it was
    written rather than being blanked, which is one fewer column the
    transition has to get right.
    """
    row   = await make_submission(await make_copy(print_))
    grade = row.grade

    await grading_repo.resolve(row, GradingStatus.CANCELLED)

    assert row.grade is grade


# ── Announcement Reads ────────────────────────────────────────────────────────

async def test_get_unnotified_returns_a_finished_row_nobody_was_told_about(
    grading_repo:    GradingRepository,
    make_copy:       Make[CardCopy],
    make_submission: Make[GradingSubmission],
    print_:          PrintRow,
) -> None:
    row = await make_submission(await make_copy(print_))

    rows = await grading_repo.get_unnotified()

    assert [read.id for read in rows] == [row.id]


async def test_get_unnotified_excludes_a_row_whose_wait_is_not_over(
    grading_repo:    GradingRepository,
    make_copy:       Make[CardCopy],
    make_submission: Make[GradingSubmission],
    print_:          PrintRow,
) -> None:
    later = datetime.now(UTC) + timedelta(hours=1)
    await make_submission(await make_copy(print_), finishes_at=later)

    assert await grading_repo.get_unnotified() == []


async def test_get_unnotified_excludes_a_row_already_stamped(
    grading_repo:    GradingRepository,
    make_copy:       Make[CardCopy],
    make_submission: Make[GradingSubmission],
    print_:          PrintRow,
) -> None:
    stamped = datetime.now(UTC) - timedelta(minutes=5)
    await make_submission(await make_copy(print_), notified_at=stamped)

    assert await grading_repo.get_unnotified() == []


@pytest.mark.parametrize(
    "status",
    [GradingStatus.CLAIMED, GradingStatus.CANCELLED],
)
async def test_get_unnotified_excludes_a_resolved_row(
    grading_repo:    GradingRepository,
    make_copy:       Make[CardCopy],
    make_submission: Make[GradingSubmission],
    print_:          PrintRow,
    status:          GradingStatus,
) -> None:
    await make_submission(await make_copy(print_), status=status)

    assert await grading_repo.get_unnotified() == []


async def test_get_unnotified_spans_players(
    grading_repo:    GradingRepository,
    make_player:     Make[Player],
    make_copy:       Make[CardCopy],
    make_submission: Make[GradingSubmission],
    print_:          PrintRow,
) -> None:
    """
    The sweep's read takes no player, so it must not be scoped to one.

    The other three reads here are deliberately player-scoped, and a
    read that inherited that scoping by copy-paste would announce only
    whichever player happened to be first.
    """
    other  = await make_player()
    mine   = await make_submission(await make_copy(print_))
    theirs = await make_submission(
        await make_copy(print_, player_id=other.id),
        player_id = other.id,
    )

    rows = await grading_repo.get_unnotified()

    assert {read.id for read in rows} == {mine.id, theirs.id}


async def test_get_unnotified_honours_the_limit_oldest_first(
    grading_repo:    GradingRepository,
    make_copy:       Make[CardCopy],
    make_submission: Make[GradingSubmission],
    print_:          PrintRow,
) -> None:
    first = await make_submission(await make_copy(print_))
    await make_submission(await make_copy(print_))

    rows = await grading_repo.get_unnotified(limit=1)

    assert [read.id for read in rows] == [first.id]


# ── Announcement Stamps ───────────────────────────────────────────────────────

async def test_mark_notified_takes_the_rows_out_of_the_read(
    grading_repo:    GradingRepository,
    make_copy:       Make[CardCopy],
    make_submission: Make[GradingSubmission],
    print_:          PrintRow,
) -> None:
    rows = [
        await make_submission(await make_copy(print_)),
        await make_submission(await make_copy(print_)),
    ]

    await grading_repo.mark_notified(rows)

    assert all(row.notified_at is not None for row in rows)
    assert await grading_repo.get_unnotified() == []


async def test_mark_notified_leaves_a_row_it_was_not_given(
    grading_repo:    GradingRepository,
    make_copy:       Make[CardCopy],
    make_submission: Make[GradingSubmission],
    print_:          PrintRow,
) -> None:
    stamped = await make_submission(await make_copy(print_))
    left    = await make_submission(await make_copy(print_))

    await grading_repo.mark_notified([stamped])

    rows = await grading_repo.get_unnotified()

    assert [read.id for read in rows] == [left.id]


async def test_mark_notified_writes_nothing_for_an_empty_sequence(
    grading_repo:    GradingRepository,
    make_copy:       Make[CardCopy],
    make_submission: Make[GradingSubmission],
    print_:          PrintRow,
) -> None:
    row = await make_submission(await make_copy(print_))

    await grading_repo.mark_notified([])

    assert row.notified_at is None
