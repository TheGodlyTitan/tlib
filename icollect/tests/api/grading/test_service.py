from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import timedelta, datetime, UTC
from random import Random

import pytest

from api.accounts import AccountService
from api.grading import (
    SubmissionNotFoundError,
    CopyAlreadyGradedError,
    CopyNotAvailableError,
    CopyNotFoundError,
    CannotAffordError,
    NoFreeSlotError,
    NotFinishedError,
    GradingService,
    GradingError,
)
from database.repositories import (
    PaymentHistoryRepository,
    GradingRepository,
    BalanceRepository,
    SettingRepository,
    CopyRepository,
)
from lib.enums import (
    GradingStatus,
    PaymentType,
    CopyGrade,
    CopyState,
    Currency,
    Setting,
)

from .conftest import (
    DEFAULT_DURATION,
    COMMON_DURATION,
    DEFAULT_COST,
    COMMON_COST,
    build_config,
)

if TYPE_CHECKING:
    from typing import (
        Awaitable,
        Callable,
    )
    from api.content import Catalog
    from database.models import CardCopy
    from database.types import AsyncSession
    from api.grading import GradingAPIConfig


type MakeOwned = Callable[..., Awaitable[CardCopy]]


# ── The Board ─────────────────────────────────────────────────────────────────

async def test_an_empty_board_reports_the_full_capacity(
    service: GradingService,
    funded:  int,
) -> None:
    board = await service.load(funded)

    assert board.is_empty
    assert board.capacity == 2
    assert board.free     == 2
    assert not board.is_full


async def test_a_board_lists_what_the_player_submitted(
    service:    GradingService,
    funded:     int,
    make_owned: MakeOwned,
) -> None:
    copy = await make_owned(funded)
    await service.submit(funded, copy.tag)

    board = await service.load(funded)

    assert board.live == 1
    assert board.free == 1
    assert [slot.tag for slot in board.slots] == [copy.tag]


async def test_a_full_board_reports_no_free_slots(
    service:    GradingService,
    funded:     int,
    make_owned: MakeOwned,
) -> None:
    for _ in range(2):
        copy = await make_owned(funded)
        await service.submit(funded, copy.tag)

    board = await service.load(funded)

    assert board.is_full
    assert board.free == 0


async def test_a_board_excludes_another_players_submissions(
    service:    GradingService,
    accounts:   AccountService,
    balances:   BalanceRepository,
    funded:     int,
    make_owned: MakeOwned,
) -> None:
    other = 900_002
    await accounts.register(other, {})
    await balances.add_balance(other, Currency.COIN, 10_000)

    mine = await make_owned(funded)
    await service.submit(funded, mine.tag)

    theirs = await make_owned(other)
    await service.submit(other, theirs.tag)

    assert [slot.tag for slot in (await service.load(funded)).slots] == [
        mine.tag,
    ]


async def test_an_unregistered_id_gets_an_empty_board(
    service: GradingService,
) -> None:
    board = await service.load(900_404)

    assert board.is_empty
    assert board.slots == ()


async def test_a_banned_player_gets_an_empty_board(
    service:    GradingService,
    accounts:   AccountService,
    funded:     int,
    make_owned: MakeOwned,
) -> None:
    """
    A board is read like a collection: status first, then the table.

    A banned player's submissions are still in the database and still
    hold their copies. What they do not get is a screen listing them,
    which is the same answer `CollectionService` and `WishlistService`
    give.
    """
    copy = await make_owned(funded)
    await service.submit(funded, copy.tag)

    await accounts.ban(funded, reason="testing", banned_by=1)

    assert (await service.load(funded)).is_empty


async def test_a_running_slot_hides_its_grade(
    service:    GradingService,
    funded:     int,
    make_owned: MakeOwned,
) -> None:
    """
    The grade is on the row from submit and withheld until the wait is
    over.

    Rolling at submit is what makes the board a pure read. Withholding
    it here is what stops the wait being skippable by anything that
    can read a board.
    """
    copy = await make_owned(funded)
    await service.submit(funded, copy.tag)

    slot = (await service.load(funded)).slots[0]

    assert not slot.is_finished
    assert slot.grade is None
    assert slot.submission.grade is CopyGrade.FINE


async def test_a_finished_slot_shows_its_grade(
    service:     GradingService,
    submissions: GradingRepository,
    funded:      int,
    make_owned:  MakeOwned,
) -> None:
    copy = await make_owned(funded)
    slot = await service.submit(funded, copy.tag)

    # Reach back and age the row, which is what the clock would do.
    row = await submissions.get_submission(funded, slot.submission.id)
    row.finishes_at = datetime.now(UTC) - timedelta(seconds=1)

    finished = (await service.load(funded)).slots[0]

    assert finished.is_finished
    assert finished.grade     is CopyGrade.FINE
    assert finished.remaining == 0.0
    assert finished.elapsed   == 1.0


async def test_a_running_slot_reports_how_far_through_it_is(
    service:    GradingService,
    funded:     int,
    make_owned: MakeOwned,
) -> None:
    copy = await make_owned(funded)
    await service.submit(funded, copy.tag)

    slot = (await service.load(funded)).slots[0]

    # Submitted a moment ago, so barely started.
    assert 0.0 <= slot.elapsed < 0.1
    assert slot.remaining == pytest.approx(COMMON_DURATION, abs=5)


# ── The Quote ─────────────────────────────────────────────────────────────────

async def test_a_quote_prices_a_listed_rarity_from_its_table(
    service:    GradingService,
    funded:     int,
    make_owned: MakeOwned,
) -> None:
    copy = await make_owned(funded, "common")

    quote = await service.resolve(funded, copy.tag)

    assert quote.cost     == COMMON_COST
    assert quote.duration == COMMON_DURATION
    assert quote.currency is Currency.COIN


async def test_a_quote_prices_an_unlisted_rarity_from_the_default(
    service:    GradingService,
    funded:     int,
    make_owned: MakeOwned,
) -> None:
    copy = await make_owned(funded, "holo")

    quote = await service.resolve(funded, copy.tag)

    assert quote.cost     == DEFAULT_COST
    assert quote.duration == DEFAULT_DURATION


async def test_a_quote_names_the_card_behind_the_tag(
    service:    GradingService,
    funded:     int,
    make_owned: MakeOwned,
) -> None:
    copy = await make_owned(funded, "holo")

    quote = await service.resolve(funded, copy.tag)

    assert quote.tag       == copy.tag
    assert quote.card.name == "Charizard"


async def test_a_quote_writes_nothing(
    service:     GradingService,
    submissions: GradingRepository,
    balances:    BalanceRepository,
    copies:      CopyRepository,
    funded:      int,
    make_owned:  MakeOwned,
) -> None:
    copy   = await make_owned(funded)
    before = await balances.get_balance(funded, Currency.COIN)

    await service.resolve(funded, copy.tag)

    assert await balances.get_balance(funded, Currency.COIN) == before
    assert await submissions.get_live(funded) == []

    held = await copies.get_by_tag(funded, copy.tag)
    assert held.state is CopyState.AVAILABLE


async def test_a_tag_is_read_case_insensitively(
    service:    GradingService,
    funded:     int,
    make_owned: MakeOwned,
) -> None:
    # The tag arrives from a free-text modal field, and copy tags are
    # upper case.
    copy = await make_owned(funded)

    quote = await service.resolve(funded, f"  {copy.tag.lower()}  ")

    assert quote.tag == copy.tag


# ── The Five Refusals ─────────────────────────────────────────────────────────
#
# Each is asserted against both `resolve` and `submit`, because the
# quote is a screen a player can sit on and the facts behind it can
# change underneath them. A refusal only `resolve` raised would be a
# confirm screen that authorises a submission the service then refuses;
# one only `submit` raised would be a price shown for a submission that
# could never happen.


@pytest.mark.parametrize("method", ["resolve", "submit"])
async def test_a_full_board_refuses_another_submission(
    service:    GradingService,
    funded:     int,
    make_owned: MakeOwned,
    method:     str,
) -> None:
    for _ in range(2):
        filled = await make_owned(funded)
        await service.submit(funded, filled.tag)

    extra = await make_owned(funded)

    with pytest.raises(NoFreeSlotError) as refusal:
        await getattr(service, method)(funded, extra.tag)

    assert refusal.value.live     == 2
    assert refusal.value.capacity == 2


@pytest.mark.parametrize("method", ["resolve", "submit"])
async def test_an_unknown_tag_is_refused(
    service: GradingService,
    funded:  int,
    method:  str,
) -> None:
    with pytest.raises(CopyNotFoundError) as refusal:
        await getattr(service, method)(funded, "ZZZZZ")

    assert refusal.value.tag == "ZZZZZ"


@pytest.mark.parametrize("method", ["resolve", "submit"])
async def test_another_players_tag_is_refused(
    service:    GradingService,
    accounts:   AccountService,
    funded:     int,
    make_owned: MakeOwned,
    method:     str,
) -> None:
    """
    A tag is unique per player, not globally.

    `get_by_tag` is player-scoped, so a tag naming somebody else's copy
    and a typo are the same answer — the player does not hold a copy by
    that name.
    """
    other = 900_003
    await accounts.register(other, {})
    theirs = await make_owned(other)

    with pytest.raises(CopyNotFoundError):
        await getattr(service, method)(funded, theirs.tag)


@pytest.mark.parametrize("method", ["resolve", "submit"])
async def test_a_copy_committed_elsewhere_is_refused(
    service:    GradingService,
    funded:     int,
    make_owned: MakeOwned,
    method:     str,
) -> None:
    copy = await make_owned(funded, state=CopyState.TRADING)

    with pytest.raises(CopyNotAvailableError) as refusal:
        await getattr(service, method)(funded, copy.tag)

    assert refusal.value.state is CopyState.TRADING


@pytest.mark.parametrize("method", ["resolve", "submit"])
async def test_a_showcased_copy_is_refused(
    service:    GradingService,
    funded:     int,
    make_owned: MakeOwned,
    method:     str,
) -> None:
    """
    Checked against `is_available`, not `is_actionable`.

    `CopyState.is_actionable` admits `SHOWCASED` as well, and a copy
    sitting in a display is not a copy that can be posted away for
    hours. If the showcase ever ships it may want to disagree.
    """
    copy = await make_owned(funded, state=CopyState.SHOWCASED)

    with pytest.raises(CopyNotAvailableError):
        await getattr(service, method)(funded, copy.tag)


@pytest.mark.parametrize("method", ["resolve", "submit"])
async def test_an_already_graded_copy_is_refused(
    service:    GradingService,
    funded:     int,
    make_owned: MakeOwned,
    method:     str,
) -> None:
    copy = await make_owned(funded, grade=CopyGrade.MINT)

    with pytest.raises(CopyAlreadyGradedError) as refusal:
        await getattr(service, method)(funded, copy.tag)

    assert refusal.value.grade is CopyGrade.MINT


@pytest.mark.parametrize("method", ["resolve", "submit"])
async def test_a_player_who_cannot_pay_is_refused(
    service:    GradingService,
    player:     int,
    make_owned: MakeOwned,
    method:     str,
) -> None:
    # `player` rather than `funded`: no balance row at all, which the
    # repository reads as zero.
    copy = await make_owned(player)

    with pytest.raises(CannotAffordError) as refusal:
        await getattr(service, method)(player, copy.tag)

    assert refusal.value.cost      == COMMON_COST
    assert refusal.value.held      == 0
    assert refusal.value.shortfall == COMMON_COST


@pytest.mark.parametrize("method", ["resolve", "submit"])
async def test_a_partial_balance_is_refused_with_the_shortfall(
    service:    GradingService,
    balances:   BalanceRepository,
    player:     int,
    make_owned: MakeOwned,
    method:     str,
) -> None:
    await balances.add_balance(player, Currency.COIN, COMMON_COST - 50)
    copy = await make_owned(player)

    with pytest.raises(CannotAffordError) as refusal:
        await getattr(service, method)(player, copy.tag)

    assert refusal.value.shortfall == 50


# ── Submitting ────────────────────────────────────────────────────────────────

async def test_a_submission_debits_the_cost(
    service:    GradingService,
    balances:   BalanceRepository,
    funded:     int,
    make_owned: MakeOwned,
) -> None:
    copy   = await make_owned(funded)
    before = await balances.get_balance(funded, Currency.COIN)

    await service.submit(funded, copy.tag)

    after = await balances.get_balance(funded, Currency.COIN)
    assert before - after == COMMON_COST


async def test_a_submission_locks_the_copy(
    service:    GradingService,
    copies:     CopyRepository,
    funded:     int,
    make_owned: MakeOwned,
) -> None:
    """
    The first writer of `CopyState.GRADING` in the project.

    Nothing else reads the lock, which is the cost named in the
    proposal: whatever next moves a copy's ownership has to check
    `state.is_available`, and nothing in the schema obliges it to.
    """
    copy = await make_owned(funded)

    await service.submit(funded, copy.tag)

    held = await copies.get_by_tag(funded, copy.tag)
    assert held.state is CopyState.GRADING


async def test_a_locked_copy_cannot_be_submitted_again(
    service:    GradingService,
    funded:     int,
    make_owned: MakeOwned,
) -> None:
    copy = await make_owned(funded)
    await service.submit(funded, copy.tag)

    with pytest.raises(CopyNotAvailableError) as refusal:
        await service.submit(funded, copy.tag)

    assert refusal.value.state is CopyState.GRADING


async def test_a_submission_writes_the_row_it_returns(
    service:     GradingService,
    submissions: GradingRepository,
    funded:      int,
    make_owned:  MakeOwned,
) -> None:
    copy = await make_owned(funded)

    slot = await service.submit(funded, copy.tag)
    live = await submissions.get_live(funded)

    assert [row.id for row in live] == [slot.submission.id]
    assert slot.submission.status   is GradingStatus.SUBMITTED
    assert slot.submission.cost     == COMMON_COST
    assert slot.submission.currency is Currency.COIN


async def test_a_submission_denormalises_the_print(
    service:    GradingService,
    funded:     int,
    make_owned: MakeOwned,
) -> None:
    # Kept so a resolved submission can still be named once its copy
    # has been soft-deleted, which `_scope()` hides from every read.
    copy = await make_owned(funded)

    slot = await service.submit(funded, copy.tag)

    assert slot.submission.print_id == copy.print_id


async def test_a_submission_times_the_wait_from_the_rarity(
    service:    GradingService,
    funded:     int,
    make_owned: MakeOwned,
) -> None:
    copy = await make_owned(funded, "holo")

    slot = await service.submit(funded, copy.tag)
    row  = slot.submission

    waited = (row.finishes_at - row.submitted_at).total_seconds()
    assert waited == DEFAULT_DURATION


async def test_a_submission_records_the_movement(
    service:            GradingService,
    session:            AsyncSession,
    flush_transactions: Callable[[], Awaitable[int]],
    funded:             int,
    make_owned:         MakeOwned,
) -> None:
    """
    The debit is logged as a purchase, referencing the print.

    Buffered rather than written on the service's own commit, so the
    entry only reaches the table once the flush runs — which is the
    exposure every other buffered movement already has, and the reason
    the root fixture exists.
    """
    copy = await make_owned(funded)

    await service.submit(funded, copy.tag)
    await flush_transactions()

    entries = await PaymentHistoryRepository(session).get_history(
        player_id = funded,
        type      = PaymentType.PURCHASE,
    )
    assert len(entries) == 1
    assert entries[0].amount    == -COMMON_COST
    assert entries[0].currency  is Currency.COIN
    assert entries[0].reference == copy.print_id


async def test_a_submission_rolls_a_grade_from_the_curve(
    session: AsyncSession,
    store:   Catalog,
    funded:  int,
    make_owned: MakeOwned,
) -> None:
    # A two-tier curve with all the weight on one of them, so the
    # assertion is about the roller reading the table rather than about
    # which number the seed produced.
    config  = build_config(grades={CopyGrade.GEM_MINT: 1, CopyGrade.POOR: 0})
    service = GradingService(
        session,
        catalog   = store,
        slots     = config.slots,
        costs     = config.costs,
        durations = config.durations,
        grades    = config.grades,
    )
    copy = await make_owned(funded)

    slot = await service.submit(funded, copy.tag)

    assert slot.submission.grade is CopyGrade.GEM_MINT


async def test_a_seeded_roll_is_reproducible(
    session:    AsyncSession,
    store:      Catalog,
    config:     GradingAPIConfig,
    funded:     int,
    make_owned: MakeOwned,
) -> None:
    """
    The whole reason `rng` is injected rather than reached for.

    Two services over the same seed roll the same tier, which is what
    lets a test drive the outcome without patching `random`.
    """
    grades = {CopyGrade.POOR: 1, CopyGrade.MINT: 1, CopyGrade.PRISTINE: 1}
    rolled = []

    for _ in range(2):
        service = GradingService(
            session,
            catalog   = store,
            slots     = 9,
            costs     = config.costs,
            durations = config.durations,
            grades    = grades,
            rng       = Random(7),
        )
        copy = await make_owned(funded)
        slot = await service.submit(funded, copy.tag)
        rolled.append(slot.submission.grade)

    assert rolled[0] is rolled[1]


# ── Cancelling ────────────────────────────────────────────────────────────────

async def test_a_cancel_unlocks_the_copy(
    service:    GradingService,
    copies:     CopyRepository,
    funded:     int,
    make_owned: MakeOwned,
) -> None:
    copy = await make_owned(funded)
    slot = await service.submit(funded, copy.tag)

    await service.cancel(funded, slot.submission.id)

    held = await copies.get_by_tag(funded, copy.tag)
    assert held.state is CopyState.AVAILABLE


async def test_a_cancel_frees_the_slot(
    service:    GradingService,
    funded:     int,
    make_owned: MakeOwned,
) -> None:
    copy = await make_owned(funded)
    slot = await service.submit(funded, copy.tag)

    await service.cancel(funded, slot.submission.id)

    assert (await service.load(funded)).is_empty


async def test_a_cancel_refunds_nothing(
    service:    GradingService,
    balances:   BalanceRepository,
    funded:     int,
    make_owned: MakeOwned,
) -> None:
    """
    The cost is sunk, which makes a cancel a decision rather than a
    free retry.

    The player is told so twice before it happens — on the confirm
    screen and in the cancel modal. Making it partial is one
    `refund_fraction` on the config and one `add_balance` in `cancel`.
    """
    copy = await make_owned(funded)
    slot = await service.submit(funded, copy.tag)

    after_debit = await balances.get_balance(funded, Currency.COIN)
    await service.cancel(funded, slot.submission.id)

    assert await balances.get_balance(funded, Currency.COIN) == after_debit


async def test_a_cancel_never_applies_the_grade(
    service:    GradingService,
    copies:     CopyRepository,
    funded:     int,
    make_owned: MakeOwned,
) -> None:
    copy = await make_owned(funded)
    slot = await service.submit(funded, copy.tag)

    await service.cancel(funded, slot.submission.id)

    held = await copies.get_by_tag(funded, copy.tag)
    assert held.grade     is None
    assert held.graded_at is None


async def test_a_cancelled_copy_can_be_submitted_again(
    service:    GradingService,
    funded:     int,
    make_owned: MakeOwned,
) -> None:
    copy = await make_owned(funded)
    slot = await service.submit(funded, copy.tag)
    await service.cancel(funded, slot.submission.id)

    again = await service.submit(funded, copy.tag)

    assert again.submission.id != slot.submission.id


async def test_cancelling_twice_is_refused(
    service:    GradingService,
    funded:     int,
    make_owned: MakeOwned,
) -> None:
    copy = await make_owned(funded)
    slot = await service.submit(funded, copy.tag)
    await service.cancel(funded, slot.submission.id)

    with pytest.raises(SubmissionNotFoundError):
        await service.cancel(funded, slot.submission.id)


async def test_cancelling_another_players_submission_is_refused(
    service:    GradingService,
    accounts:   AccountService,
    funded:     int,
    make_owned: MakeOwned,
) -> None:
    other = 900_004
    await accounts.register(other, {})

    copy = await make_owned(funded)
    slot = await service.submit(funded, copy.tag)

    with pytest.raises(SubmissionNotFoundError):
        await service.cancel(other, slot.submission.id)


async def test_cancelling_an_unknown_submission_is_refused(
    service: GradingService,
    funded:  int,
) -> None:
    with pytest.raises(SubmissionNotFoundError) as refusal:
        await service.cancel(funded, 9_999)

    assert refusal.value.submission_id == 9_999


# ── Claiming ──────────────────────────────────────────────────────────────────

async def _finish(
    submissions:   GradingRepository,
    player_id:     int,
    submission_id: int,
) -> None:
    """Age a live submission past its finish time, as the clock would."""
    row = await submissions.get_submission(player_id, submission_id)
    row.finishes_at = datetime.now(UTC) - timedelta(seconds=1)


async def test_a_claim_before_the_wait_is_over_is_refused(
    service:    GradingService,
    funded:     int,
    make_owned: MakeOwned,
) -> None:
    copy = await make_owned(funded)
    slot = await service.submit(funded, copy.tag)

    with pytest.raises(NotFinishedError) as refusal:
        await service.claim(funded, slot.submission.id)

    assert refusal.value.finishes_at == slot.submission.finishes_at


async def test_a_refused_claim_writes_nothing(
    service:    GradingService,
    copies:     CopyRepository,
    funded:     int,
    make_owned: MakeOwned,
) -> None:
    copy = await make_owned(funded)
    slot = await service.submit(funded, copy.tag)

    with pytest.raises(NotFinishedError):
        await service.claim(funded, slot.submission.id)

    held = await copies.get_by_tag(funded, copy.tag)
    assert held.grade is None
    assert held.state is CopyState.GRADING


async def test_a_claim_writes_the_grade_onto_the_copy(
    service:     GradingService,
    submissions: GradingRepository,
    copies:      CopyRepository,
    funded:      int,
    make_owned:  MakeOwned,
) -> None:
    copy = await make_owned(funded)
    slot = await service.submit(funded, copy.tag)
    await _finish(submissions, funded, slot.submission.id)

    result = await service.claim(funded, slot.submission.id)

    held = await copies.get_by_tag(funded, copy.tag)
    assert result.grade is CopyGrade.FINE
    assert held.grade   is CopyGrade.FINE
    assert held.is_graded


async def test_a_claim_stamps_when_it_was_graded(
    service:     GradingService,
    submissions: GradingRepository,
    copies:      CopyRepository,
    funded:      int,
    make_owned:  MakeOwned,
) -> None:
    copy = await make_owned(funded)
    slot = await service.submit(funded, copy.tag)
    await _finish(submissions, funded, slot.submission.id)

    await service.claim(funded, slot.submission.id)

    held = await copies.get_by_tag(funded, copy.tag)
    assert held.graded_at is not None


async def test_a_claim_unlocks_the_copy(
    service:     GradingService,
    submissions: GradingRepository,
    copies:      CopyRepository,
    funded:      int,
    make_owned:  MakeOwned,
) -> None:
    copy = await make_owned(funded)
    slot = await service.submit(funded, copy.tag)
    await _finish(submissions, funded, slot.submission.id)

    await service.claim(funded, slot.submission.id)

    held = await copies.get_by_tag(funded, copy.tag)
    assert held.state is CopyState.AVAILABLE


async def test_a_claim_frees_the_slot_and_resolves_the_row(
    service:     GradingService,
    submissions: GradingRepository,
    funded:      int,
    make_owned:  MakeOwned,
) -> None:
    copy = await make_owned(funded)
    slot = await service.submit(funded, copy.tag)
    await _finish(submissions, funded, slot.submission.id)

    await service.claim(funded, slot.submission.id)

    row = await submissions.get_submission(funded, slot.submission.id)
    assert row.status      is GradingStatus.CLAIMED
    assert row.resolved_at is not None
    assert (await service.load(funded)).is_empty


async def test_a_second_claim_is_refused(
    service:     GradingService,
    submissions: GradingRepository,
    funded:      int,
    make_owned:  MakeOwned,
) -> None:
    """
    A double press grades once.

    Idempotent without a lock: the refusal is read off the status
    column, which is written in the same transaction as the grade.
    """
    copy = await make_owned(funded)
    slot = await service.submit(funded, copy.tag)
    await _finish(submissions, funded, slot.submission.id)
    await service.claim(funded, slot.submission.id)

    with pytest.raises(SubmissionNotFoundError):
        await service.claim(funded, slot.submission.id)


async def test_claiming_another_players_submission_is_refused(
    service:     GradingService,
    submissions: GradingRepository,
    accounts:    AccountService,
    funded:      int,
    make_owned:  MakeOwned,
) -> None:
    other = 900_005
    await accounts.register(other, {})

    copy = await make_owned(funded)
    slot = await service.submit(funded, copy.tag)
    await _finish(submissions, funded, slot.submission.id)

    with pytest.raises(SubmissionNotFoundError):
        await service.claim(other, slot.submission.id)


async def test_claiming_a_cancelled_submission_is_refused(
    service:     GradingService,
    submissions: GradingRepository,
    funded:      int,
    make_owned:  MakeOwned,
) -> None:
    copy = await make_owned(funded)
    slot = await service.submit(funded, copy.tag)
    await service.cancel(funded, slot.submission.id)
    await _finish(submissions, funded, slot.submission.id)

    with pytest.raises(SubmissionNotFoundError):
        await service.claim(funded, slot.submission.id)


async def test_a_claimed_copy_cannot_be_graded_again(
    service:     GradingService,
    submissions: GradingRepository,
    funded:      int,
    make_owned:  MakeOwned,
) -> None:
    copy = await make_owned(funded)
    slot = await service.submit(funded, copy.tag)
    await _finish(submissions, funded, slot.submission.id)
    result = await service.claim(funded, slot.submission.id)

    with pytest.raises(CopyAlreadyGradedError) as refusal:
        await service.submit(funded, copy.tag)

    assert refusal.value.grade is result.grade


async def test_a_claim_on_a_soft_deleted_copy_is_refused_and_writes_nothing(
    service:     GradingService,
    submissions: GradingRepository,
    copies:      CopyRepository,
    funded:      int,
    make_owned:  MakeOwned,
) -> None:
    """
    The one of the three unresolvable states with a plausible cause.

    `CopyRepository._scope()` hides a soft-deleted copy from every
    read, so a copy deleted while at the grader cannot be graded. The
    base error is raised rather than a worded refusal, because the
    player neither caused it nor can act on it, and the submission
    stays live so the claim works again once the copy is restored.
    """
    copy = await make_owned(funded)
    slot = await service.submit(funded, copy.tag)
    await _finish(submissions, funded, slot.submission.id)

    await copies.soft_delete(copy.id)

    with pytest.raises(GradingError):
        await service.claim(funded, slot.submission.id)

    row = await submissions.get_submission(funded, slot.submission.id)
    assert row.status is GradingStatus.SUBMITTED
    assert row.resolved_at is None


async def test_a_claim_names_the_card_it_graded(
    service:     GradingService,
    submissions: GradingRepository,
    funded:      int,
    make_owned:  MakeOwned,
) -> None:
    copy = await make_owned(funded, "holo")
    slot = await service.submit(funded, copy.tag)
    await _finish(submissions, funded, slot.submission.id)

    result = await service.claim(funded, slot.submission.id)

    assert result.tag       == copy.tag
    assert result.card.name == "Charizard"


# ── Sweeping ──────────────────────────────────────────────────────────────────

async def test_take_ready_returns_a_slot_for_a_finished_submission(
    service:     GradingService,
    submissions: GradingRepository,
    funded:      int,
    make_owned:  MakeOwned,
) -> None:
    copy = await make_owned(funded)
    slot = await service.submit(funded, copy.tag)
    await _finish(submissions, funded, slot.submission.id)

    ready = await service.take_ready()

    assert [found.tag for found in ready] == [copy.tag]


async def test_take_ready_ignores_a_submission_still_running(
    service:    GradingService,
    funded:     int,
    make_owned: MakeOwned,
) -> None:
    copy = await make_owned(funded)
    await service.submit(funded, copy.tag)

    assert await service.take_ready() == ()


async def test_take_ready_hands_a_submission_over_once(
    service:     GradingService,
    submissions: GradingRepository,
    funded:      int,
    make_owned:  MakeOwned,
) -> None:
    """
    The second sweep finds nothing the first one took.

    The stamp is written before the caller has sent anything, which is
    what keeps a DM the bot cannot deliver from being retried on every
    firing for the rest of the submission's life.
    """
    copy = await make_owned(funded)
    slot = await service.submit(funded, copy.tag)
    await _finish(submissions, funded, slot.submission.id)

    assert len(await service.take_ready()) == 1
    assert await service.take_ready() == ()


async def test_take_ready_skips_a_player_who_turned_it_off(
    service:     GradingService,
    submissions: GradingRepository,
    settings:    SettingRepository,
    funded:      int,
    make_owned:  MakeOwned,
) -> None:
    copy = await make_owned(funded)
    slot = await service.submit(funded, copy.tag)
    await _finish(submissions, funded, slot.submission.id)

    await settings.set_setting(
        funded, Setting.GRADING_NOTIFICATIONS, False,
    )

    assert await service.take_ready() == ()


async def test_take_ready_stamps_a_row_it_did_not_return(
    service:     GradingService,
    submissions: GradingRepository,
    settings:    SettingRepository,
    funded:      int,
    make_owned:  MakeOwned,
) -> None:
    """
    A player who declined still has their rows taken out of the read.

    Otherwise every sweep for the rest of the submission's life reads
    the row, asks the setting about it and discards it again.
    """
    copy = await make_owned(funded)
    slot = await service.submit(funded, copy.tag)
    await _finish(submissions, funded, slot.submission.id)

    await settings.set_setting(
        funded, Setting.GRADING_NOTIFICATIONS, False,
    )
    await service.take_ready()

    assert await submissions.get_unnotified() == []


async def test_take_ready_leaves_the_submission_claimable(
    service:     GradingService,
    submissions: GradingRepository,
    funded:      int,
    make_owned:  MakeOwned,
) -> None:
    """
    Announcing a wait is not resolving it.

    The sweep writes one timestamp and nothing else, so the player
    still claims the card the way they would have had nothing told
    them about it.
    """
    copy = await make_owned(funded)
    slot = await service.submit(funded, copy.tag)
    await _finish(submissions, funded, slot.submission.id)

    await service.take_ready()
    result = await service.claim(funded, slot.submission.id)

    assert result.tag == copy.tag
