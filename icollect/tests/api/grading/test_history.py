from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import timedelta, datetime, UTC

from api.accounts import AccountService
from api.grading import GradingService
from database.repositories import GradingRepository
from lib.enums import (
    GradingStatus,
    CopyGrade,
)

from tests.database.helpers import persist
from tests.database.factories import build_submission

if TYPE_CHECKING:
    from typing import (
        Awaitable,
        Callable,
    )
    from database.models import CardCopy
    from database.types import AsyncSession
    from database.repositories import CopyRepository


type MakeOwned = Callable[..., Awaitable[CardCopy]]


# The history is a read over rows the service itself writes, so a test
# about a real claim makes one through `submit` and `claim`. A test
# about the shape of the read instead (the cap, the ordering, a print
# the catalog cannot name) puts its rows in through `build_submission`:
# a hundred and one submissions through the service is a hundred and
# one debits and as many payment rows, for a test about a `LIMIT`.


async def claim_one(
    service:     GradingService,
    submissions: GradingRepository,
    player_id:   int,
    copy:        CardCopy,
) -> int:
    """
    Submit a copy, age it past the wait, and claim it.

    Returns
    -------
    `int`
        The claimed submission's ID.
    """
    slot = await service.submit(player_id, copy.tag)
    row  = await submissions.get_submission(player_id, slot.submission.id)

    row.finishes_at = datetime.now(UTC) - timedelta(seconds=1)
    await service.claim(player_id, row.id)

    return row.id


# ── What It Discloses ─────────────────────────────────────────────────────────

async def test_the_history_lists_a_card_the_player_claimed(
    service:     GradingService,
    submissions: GradingRepository,
    funded:      int,
    make_owned:  MakeOwned,
) -> None:
    copy = await make_owned(funded)
    await claim_one(service, submissions, funded, copy)

    claims = await service.load_history(funded)

    assert len(claims) == 1
    assert claims[0].grade     is CopyGrade.FINE
    assert claims[0].card.name == "Pidgey"


async def test_the_history_leaves_out_a_submission_still_running(
    service:    GradingService,
    funded:     int,
    make_owned: MakeOwned,
) -> None:
    copy = await make_owned(funded)
    await service.submit(funded, copy.tag)

    assert await service.load_history(funded) == []


async def test_the_history_leaves_out_a_cancelled_submission(
    service:    GradingService,
    funded:     int,
    make_owned: MakeOwned,
) -> None:
    """
    A cancelled submission is a card that was never graded.

    The row keeps the grade it rolled and never applies it, so a
    history that listed it would put a grade on screen for a card
    that does not carry one.
    """
    copy = await make_owned(funded)
    slot = await service.submit(funded, copy.tag)

    await service.cancel(funded, slot.submission.id)

    assert await service.load_history(funded) == []


async def test_the_history_excludes_another_players_claims(
    service:     GradingService,
    submissions: GradingRepository,
    accounts:    AccountService,
    session:     AsyncSession,
    funded:      int,
    make_owned:  MakeOwned,
) -> None:
    other = 900_777
    await accounts.register(other, {})

    copy = await make_owned(funded)
    await claim_one(service, submissions, funded, copy)

    theirs = await make_owned(other)
    await persist(session, build_submission(
        other,
        theirs.id,
        theirs.print_id,
        status      = GradingStatus.CLAIMED,
        resolved_at = datetime.now(UTC),
    ))

    claims = await service.load_history(other)

    assert len(claims) == 1
    assert claims[0].submission.player_id == other


# ── Account Status ────────────────────────────────────────────────────────────

async def test_a_banned_player_reads_an_empty_history(
    service:     GradingService,
    submissions: GradingRepository,
    accounts:    AccountService,
    funded:      int,
    make_owned:  MakeOwned,
) -> None:
    """
    Status first, then the table, the way `load` reads a board.

    Their claims are still in the database. What they do not get is a
    screen listing them, which is the answer every other player-facing
    read in the project gives.
    """
    copy = await make_owned(funded)
    await claim_one(service, submissions, funded, copy)

    await accounts.ban(funded, reason="testing", banned_by=1)

    assert await service.load_history(funded) == []


async def test_an_unregistered_id_reads_an_empty_history(
    service: GradingService,
) -> None:
    assert await service.load_history(900_404) == []


# ── The Shape Of The Read ─────────────────────────────────────────────────────

async def test_the_history_reads_the_newest_claim_first(
    service:    GradingService,
    session:    AsyncSession,
    funded:     int,
    make_owned: MakeOwned,
) -> None:
    now = datetime.now(UTC)

    for minutes in (0, 30, 60):
        copy = await make_owned(funded)
        await persist(session, build_submission(
            funded,
            copy.id,
            copy.print_id,
            status      = GradingStatus.CLAIMED,
            resolved_at = now - timedelta(minutes=minutes),
        ))

    claims = await service.load_history(funded)
    dates  = [claim.resolved_at for claim in claims]

    assert dates == sorted(dates, reverse=True)


async def test_the_history_stops_at_a_hundred_claims(
    service:    GradingService,
    session:    AsyncSession,
    funded:     int,
    make_owned: MakeOwned,
) -> None:
    """
    A bounded window, matching `PaymentsService.HISTORY_LIMIT`.

    A player with more claims than this sees their most recent hundred
    and is not told the rest exist, which is the same silence
    `/transactions` keeps at the same figure.
    """
    now = datetime.now(UTC)

    for index in range(GradingService.HISTORY_LIMIT + 1):
        copy = await make_owned(funded)
        await persist(session, build_submission(
            funded,
            copy.id,
            copy.print_id,
            status      = GradingStatus.CLAIMED,
            resolved_at = now - timedelta(minutes=index),
        ))

    claims = await service.load_history(funded)

    assert len(claims) == GradingService.HISTORY_LIMIT


async def test_a_claim_naming_a_print_outside_the_catalog_is_dropped(
    service:    GradingService,
    session:    AsyncSession,
    funded:     int,
    make_owned: MakeOwned,
) -> None:
    """
    Dropped before the count rather than after it.

    A print the catalog cannot name has nothing to render: the card's
    name and its number are the catalog's, not the submission's. The
    board drops the same row for the same reason.
    """
    kept = await make_owned(funded)
    await persist(session, build_submission(
        funded,
        kept.id,
        kept.print_id,
        status      = GradingStatus.CLAIMED,
        resolved_at = datetime.now(UTC),
    ))

    orphan = await make_owned(funded)
    await persist(session, build_submission(
        funded,
        orphan.id,
        "not-a-print",
        status      = GradingStatus.CLAIMED,
        resolved_at = datetime.now(UTC),
    ))

    claims = await service.load_history(funded)

    assert len(claims) == 1
    assert claims[0].print.id == kept.print_id


async def test_a_claim_outlives_the_copy_it_names(
    service:     GradingService,
    submissions: GradingRepository,
    copies:      CopyRepository,
    funded:      int,
    make_owned:  MakeOwned,
) -> None:
    """
    The history resolves its print through the catalog, not the copy.

    `CopyRepository._scope()` hides a soft-deleted copy from every
    inherited read, so a history built on copies would start losing
    rows a player has every right to see. This is the case the
    denormalised `print_id` on the submission is carried for.
    """
    copy = await make_owned(funded)
    await claim_one(service, submissions, funded, copy)

    await copies.soft_delete(copy.id)

    claims = await service.load_history(funded)

    assert len(claims) == 1
    assert claims[0].card.name == "Pidgey"
