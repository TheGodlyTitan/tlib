from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    ClassVar,
)
from datetime import timedelta, datetime, UTC
import logging

from lib.enums import (
    GradingStatus,
    PaymentType,
    CopyState,
    Setting,
)
from database.repositories import (
    GradingRepository,
    BalanceRepository,
    SettingRepository,
    CopyRepository,
)
from api.accounts import (
    AccountStatus,
    AccountService,
    status_cache,
)
from api.economy import TransactionService

from .errors import (
    SubmissionNotFoundError,
    CopyAlreadyGradedError,
    CopyNotAvailableError,
    CopyNotFoundError,
    CannotAffordError,
    NoFreeSlotError,
    NotFinishedError,
    GradingError,
)
from .rolling import GradeRoller
from .types import (
    PendingSubmission,
    GradingBoard,
    GradingClaim,
    GradingSlot,
    ClaimResult,
)

if TYPE_CHECKING:
    from typing import Sequence
    from random import Random
    from database.models import GradingSubmission, CardCopy
    from database.types import AsyncSession
    from lib.types import PlayerID
    from api.content import (
        Catalog,
        Print,
    )
    from .config import (
        DurationConfig,
        GradeWeights,
        CostConfig,
    )


__all__ = (
    "GradingService",
)


LOG = logging.getLogger(__name__)


class GradingService:
    """
    Sends a player's copies away to be graded, and gives them back with
    a grade on them.

    Six methods: the board, the history, the quote, the submission, the
    cancellation and the claim. The first three write nothing; the last
    three write inside the one session `iCollectAPI.get_service`
    commits or rolls back as a unit.

    The grade is rolled at submit, not at claim, so the board can show
    the outcome of a finished slot without writing on a read. A
    submitted copy is locked at `CopyState.GRADING`, and `cancel` and
    `claim` are the only things that put it back.
    """

    HISTORY_LIMIT: ClassVar[int] = 100
    """How many claims `load_history` reads before paging in memory."""

    SWEEP_LIMIT: ClassVar[int] = 50
    """How many announcements one `take_ready` may take at a time."""

    def __init__(
        self,
        session:   AsyncSession,
        *,
        catalog:   Catalog,
        slots:     int,
        costs:     CostConfig,
        durations: DurationConfig,
        grades:    GradeWeights,
        rng:       Random | None = None,
    ) -> None:
        self._catalog   = catalog
        self._slots     = slots
        self._costs     = costs
        self._durations = durations
        self._roller    = GradeRoller(grades, rng=rng)

        self._accounts     = AccountService(session, cache=status_cache())
        self._submissions  = GradingRepository(session)
        self._copies       = CopyRepository(session)
        self._balances     = BalanceRepository(session)
        self._settings     = SettingRepository(session)
        self._transactions = TransactionService(session)

    # ── The Board ─────────────────────────────────────────────────────────────

    async def load(self, player_id: PlayerID, /) -> GradingBoard:
        """
        Gather what one Discord ID has at the grader.

        Returns
        -------
        `GradingBoard`
            The board, empty for any account state but ACTIVE. A
            caller cannot tell an unregistered ID from a registered
            one with no submissions.
        """
        status = await self._accounts.get_status(player_id)

        if status is not AccountStatus.ACTIVE:
            return GradingBoard(capacity=self._slots, live=0)

        rows    = await self._submissions.get_live(player_id)
        read_at = datetime.now(UTC)

        return GradingBoard(
            capacity = self._slots,
            live     = len(rows),
            slots    = await self._resolve(rows, read_at),
        )

    # ── The History ───────────────────────────────────────────────────────────

    async def load_history(
        self,
        player_id: PlayerID,
        /,
    ) -> list[GradingClaim]:
        """
        Read what one player has had graded, newest first.

        Claims only; the grade a cancelled submission rolled is never
        disclosed. Each row is paired with its print through the
        catalog rather than through the copy it names, and a print the
        catalog cannot resolve drops the row.

        Returns
        -------
        `list[GradingClaim]`
            Their newest claims, empty for a player who has never
            claimed one and for any account state but ACTIVE.
        """
        status = await self._accounts.get_status(player_id)

        if status is not AccountStatus.ACTIVE:
            return []

        rows = await self._submissions.get_claims(
            player_id,
            limit = self.HISTORY_LIMIT,
        )
        claims: list[GradingClaim] = []

        for row in rows:
            print_ = self._catalog.print(row.print_id)

            if print_ is None:
                LOG.debug(
                    "Claim %s names print %s, which is not in the catalog.",
                    row.id,
                    row.print_id,
                )
                continue

            claims.append(GradingClaim(submission=row, print=print_))

        return claims

    # ── The Sweep ─────────────────────────────────────────────────────────────

    async def take_ready(self) -> tuple[GradingSlot, ...]:
        """
        Take the announcements owed for submissions that have finished.

        Spans players, and takes no ID because no player is asking.
        Every row read is stamped as announced before anything is
        returned, so a submission is handed over once and a message
        that cannot be delivered is not retried on the next sweep.

        A row whose player has turned `GRADING_NOTIFICATIONS` off is
        stamped with the rest and not returned. So is one whose copy
        or print cannot be resolved.

        At most `SWEEP_LIMIT` rows per call, oldest first; the sweeps
        after it take the rest.

        Returns
        -------
        `tuple[GradingSlot, ...]`
            One slot per announcement to send, oldest first, or empty
            when nothing finished since the last sweep.
        """
        rows = await self._submissions.get_unnotified(
            limit = self.SWEEP_LIMIT,
        )

        if not rows:
            return ()

        await self._submissions.mark_notified(rows)

        wanted: list[GradingSubmission] = []

        for row in rows:
            player_id = row.player_id

            if await self._wants_notification(player_id):
                wanted.append(row)

        return await self._resolve(wanted, datetime.now(UTC))

    async def _wants_notification(self, player_id: PlayerID, /) -> bool:
        """
        Whether this player wants a DM when a card comes back graded.

        Returns
        -------
        `bool`
            Their choice, or the setting's default if they have never
            made one.
        """
        return await self._settings.is_enabled(
            player_id, Setting.GRADING_NOTIFICATIONS,
        )

    # ── The Quote ─────────────────────────────────────────────────────────────

    async def resolve(
        self,
        player_id: PlayerID,
        tag:       str,
        /,
    ) -> PendingSubmission:
        """
        Price a submission without making it.

        Writes nothing, and raises every refusal `submit` raises in the
        same order, so a player is never shown a price for a
        submission that cannot happen.

        Parameters
        ----------
        tag : `str`
            The copy's tag, as typed. Matched case-insensitively.

        Returns
        -------
        `PendingSubmission`
            What the submission would cost and how long it would take.

        Raises
        ------
        `NoFreeSlotError`
            If every slot is occupied.
        `CopyNotFoundError`
            If the player holds no copy with that tag.
        `CopyNotAvailableError`
            If the copy is committed to something else.
        `CopyAlreadyGradedError`
            If the copy already carries a grade.
        `CannotAffordError`
            If the player cannot cover the cost.
        """
        copy, print_ = await self._require_copy(player_id, tag)
        rarity       = print_.card.rarity

        cost     = self._costs.resolve(rarity)
        currency = self._costs.currency

        await self._require_funds(player_id, cost)

        return PendingSubmission(
            copy     = copy,
            print    = print_,
            currency = currency,
            cost     = cost,
            duration = self._durations.resolve(rarity),
        )

    # ── Submitting ────────────────────────────────────────────────────────────

    async def submit(
        self,
        player_id: PlayerID,
        tag:       str,
        /,
    ) -> GradingSlot:
        """
        Pay for a copy to be graded and send it away.

        Re-runs every check `resolve` ran, because the quote is a
        screen a player can sit on while the facts behind it change.
        The debit, the movement, the copy's lock, the roll and the
        insert all land on one transaction, so the money is never gone
        without the submission.

        Returns
        -------
        `GradingSlot`
            The submission that was made, as the board would render it.

        Raises
        ------
        `NoFreeSlotError`
            If every slot is occupied.
        `CopyNotFoundError`
            If the player holds no copy with that tag.
        `CopyNotAvailableError`
            If the copy is committed to something else.
        `CopyAlreadyGradedError`
            If the copy already carries a grade.
        `CannotAffordError`
            If the player cannot cover the cost. Nothing is written.
        """
        copy, print_ = await self._require_copy(player_id, tag)
        rarity       = print_.card.rarity

        cost     = self._costs.resolve(rarity)
        currency = self._costs.currency
        duration = self._durations.resolve(rarity)

        # The debit carries its own `balance >= amount` clause, so this
        # is the check and the write in one statement rather than a
        # read a concurrent purchase could spend the difference behind.
        balance = await self._balances.deduct_balance(
            player_id, currency, cost,
        )

        if balance is None:
            held = await self._balances.get_balance(player_id, currency)
            raise CannotAffordError(currency, cost, held)

        await self._transactions.player_to_system(
            player_id,
            type      = PaymentType.PURCHASE,
            currency  = currency,
            amount    = cost,
            balance   = balance,
            reference = print_.id,
        )

        submitted_at = datetime.now(UTC)
        copy.state   = CopyState.GRADING

        row = await self._submissions.create(
            player_id    = int(player_id),
            copy_id      = copy.id,
            print_id     = copy.print_id,
            status       = GradingStatus.SUBMITTED,
            grade        = self._roller.roll(),
            currency     = currency,
            cost         = cost,
            submitted_at = submitted_at,
            finishes_at  = submitted_at + timedelta(seconds=duration),
        )

        LOG.info(
            "Player %s submitted copy %s for grading, %d %s, %ds.",
            player_id,
            copy.tag,
            cost,
            currency.value,
            duration,
        )
        return GradingSlot(
            submission = row,
            copy       = copy,
            print      = print_,
            read_at    = submitted_at,
        )

    # ── Resolving ─────────────────────────────────────────────────────────────

    async def cancel(
        self,
        player_id:     PlayerID,
        submission_id: int,
        /,
    ) -> None:
        """
        Withdraw a submission, returning the copy and nothing else.

        No refund: the cost is spent the moment it is paid. The rolled
        grade stays on the row, is never applied, and is never
        rendered, so the player does not learn what they gave up.

        Raises
        ------
        `SubmissionNotFoundError`
            If the player holds no live submission with that ID.
        """
        row  = await self._require_live(player_id, submission_id)
        copy = await self._copies.get(row.copy_id)

        if copy is not None:
            copy.state = CopyState.AVAILABLE

        await self._submissions.resolve(row, GradingStatus.CANCELLED)

        LOG.info(
            "Player %s cancelled grading submission %s.",
            player_id,
            submission_id,
        )

    async def claim(
        self,
        player_id:     PlayerID,
        submission_id: int,
        /,
    ) -> ClaimResult:
        """
        Collect a finished submission, writing its grade onto the copy.

        The status is written in the same transaction as the grade, so
        a second press finds no live submission and the claim is
        idempotent without a lock.

        Returns
        -------
        `ClaimResult`
            The graded copy, its print, and the grade applied.

        Raises
        ------
        `SubmissionNotFoundError`
            If the player holds no live submission with that ID, which
            includes one already claimed.
        `NotFinishedError`
            If the wait is not over.
        `GradingError`
            If the row cannot be resolved into something to grade: its
            copy has been soft-deleted, its print is not in the
            current catalog, or it carries no rolled grade. Nothing is
            written, so the submission stays live and the claim can be
            retried.
        """
        row = await self._require_live(player_id, submission_id)

        if datetime.now(UTC) < row.finishes_at:
            raise NotFinishedError(row.finishes_at)

        # Three things a live row is expected to resolve into, and the
        # one place they are checked together. A copy soft-deleted
        # while at the grader is the only one that has a plausible
        # cause; the other two would mean a print synced since the
        # catalog was built, or a row written by something other than
        # `submit`. Each is raised as the base error rather than as a
        # worded refusal, because none of them is the player's doing.
        copy   = await self._copies.get(row.copy_id)
        print_ = self._catalog.print(row.print_id)
        grade  = row.grade

        if copy is None or print_ is None or grade is None:
            LOG.error(
                "Submission %s cannot be claimed: copy=%s print=%s grade=%s.",
                submission_id,
                row.copy_id if copy is None else "ok",
                row.print_id if print_ is None else "ok",
                "missing" if grade is None else "ok",
            )
            raise GradingError(
                f"Submission {submission_id} has nothing to grade.",
            )

        copy.grade     = grade
        copy.graded_at = datetime.now(UTC)
        copy.state     = CopyState.AVAILABLE

        await self._submissions.resolve(row, GradingStatus.CLAIMED)

        LOG.info(
            "Player %s claimed copy %s at grade %s.",
            player_id,
            copy.tag,
            grade.short,
        )
        return ClaimResult(copy=copy, print=print_, grade=grade)

    # ── Guards ────────────────────────────────────────────────────────────────

    async def _require_copy(
        self,
        player_id: PlayerID,
        tag:       str,
    ) -> tuple[CardCopy, Print]:
        """
        Resolve a tag to a submittable copy, or refuse.

        The four checks `resolve` and `submit` share, cheapest refusal
        first. The balance is not among them: `submit` takes it from
        the debit's own refusal instead.

        Returns
        -------
        `tuple[CardCopy, Print]`
            The copy and its resolved print.

        Raises
        ------
        `NoFreeSlotError`
            If every slot is occupied.
        `CopyNotFoundError`
            If the player holds no such copy, or the catalog cannot
            name its print.
        `CopyNotAvailableError`
            If the copy is committed to something else.
        `CopyAlreadyGradedError`
            If the copy already carries a grade.
        """
        live = len(await self._submissions.get_live(player_id))
        if live >= self._slots:
            raise NoFreeSlotError(live, self._slots)

        wanted = tag.strip().upper()
        copy   = await self._copies.get_by_tag(player_id, wanted)

        if copy is None:
            raise CopyNotFoundError(wanted)

        if not copy.state.is_available:
            raise CopyNotAvailableError(copy.tag, copy.state)

        if copy.is_graded:
            raise CopyAlreadyGradedError(copy.tag, copy.grade)

        print_ = self._catalog.print(copy.print_id)
        if print_ is None:
            # A print synced since the catalog was last built. The copy
            # is real and the player holds it; what cannot be done is
            # price it, because the cost comes from the card's rarity.
            LOG.debug(
                "Copy %s names print %s, which is not in the catalog.",
                copy.tag,
                copy.print_id,
            )
            raise CopyNotFoundError(copy.tag)

        return copy, print_

    async def _require_funds(self, player_id: PlayerID, cost: int) -> None:
        """
        Refuse a quote the player could not pay for.

        The quote's check only. `submit` relies on the debit's own
        `WHERE`, which leaves no window for a concurrent purchase to
        spend the difference.

        Raises
        ------
        `CannotAffordError`
            If the player holds less than `cost`.
        """
        currency = self._costs.currency
        held     = await self._balances.get_balance(player_id, currency)

        if held < cost:
            raise CannotAffordError(currency, cost, held)

    async def _require_live(
        self,
        player_id:     PlayerID,
        submission_id: int,
    ) -> GradingSubmission:
        """
        Resolve a submission ID to the player's own live row, or refuse.

        Scoped to the player in the query rather than compared after
        the fetch, so a replayed or guessed ID never reads a row it is
        then refused.

        Returns
        -------
        `GradingSubmission`
            The live submission.

        Raises
        ------
        `SubmissionNotFoundError`
            If the ID names nothing, names somebody else's submission,
            or names one already claimed or cancelled.
        """
        row = await self._submissions.get_submission(
            player_id,
            submission_id,
            status = GradingStatus.SUBMITTED,
        )

        if row is None:
            raise SubmissionNotFoundError(submission_id)

        return row

    # ── Internals ─────────────────────────────────────────────────────────────

    async def _resolve(
        self,
        rows:    Sequence[GradingSubmission],
        read_at: datetime,
    ) -> tuple[GradingSlot, ...]:
        """
        Turn submission rows into renderable slots.

        One primary-key lookup per row, which `slots` being capped at
        25 by config keeps bounded. A row whose copy or print cannot
        be resolved is dropped and logged, but still occupies
        capacity: `GradingBoard` counts free slots off the row count,
        not off what it could draw.

        Parameters
        ----------
        rows : `Sequence[GradingSubmission]`
            The live submissions, in the order they should render.
        read_at : `datetime`
            The instant the whole board is resolved against.

        Returns
        -------
        `tuple[GradingSlot, ...]`
            One slot per renderable row, in the same order.
        """
        slots: list[GradingSlot] = []

        for row in rows:
            copy = await self._copies.get(row.copy_id)

            if copy is None:
                LOG.debug(
                    "Submission %s names copy %s, which cannot be read.",
                    row.id,
                    row.copy_id,
                )
                continue

            print_ = self._catalog.print(row.print_id)

            if print_ is None:
                LOG.debug(
                    "Submission %s names print %s, which is not in the "
                    "catalog.",
                    row.id,
                    row.print_id,
                )
                continue

            slots.append(GradingSlot(
                submission = row,
                copy       = copy,
                print      = print_,
                read_at    = read_at,
            ))

        return tuple(slots)
