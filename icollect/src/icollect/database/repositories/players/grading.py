from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    ClassVar,
)
from datetime import datetime, UTC

from lib.enums import GradingStatus

from ...models import GradingSubmission

from ..repository import CrudRepository

if TYPE_CHECKING:
    from typing import Sequence
    from lib.types import PlayerID


__all__ = (
    "GradingRepository",
)


class GradingRepository(
    CrudRepository[GradingSubmission, int]
):
    """
    Data access layer for GradingSubmission models — one row per copy a
    player has sent to be graded.

    The one repository under `players/` built on `CrudRepository`
    besides `PlayerRepository`, because a submission is keyed on an `id`
    of its own rather than on whose it is: a player holds several at
    once, and a resolution addresses one of them.

    Reads are scoped by the caller, never here
    ------------------------------------------
    `_scope()` is left alone, so the inherited `get` can reach any row.
    Every read a service performs on one player's behalf goes through
    `get_live`, `get_claims` or `get_submission`, all three of which
    take the player, so a submission ID typed or replayed by one
    player cannot resolve another player's row. That check is a filter
    on the query rather than a comparison after the fetch, which is
    what keeps a refusal from needing the row it refuses.

    `get_unnotified` is the one read that spans players. It serves the
    sweep rather than a player, and takes no ID because there is no
    player asking.

    No business logic. Whether a slot is free, what a submission costs,
    and whether `finishes_at` has passed are all `GradingService`'s.
    This layer writes the row it is handed and reads back what it was
    asked for.
    """

    MODEL: ClassVar[type[GradingSubmission]] = GradingSubmission

    ENTITY: ClassVar[str] = "grading submission"

    # Oldest first, which is the order the slots were filled in and so
    # the order the board reads. `id` rather than `submitted_at`: one
    # player can fill two slots inside one second, and the key already
    # carries insertion order.
    ORDER_BY: ClassVar[tuple[str, ...]] = ("id",)

    # ── Retrieve ──────────────────────────────────────────────────────────────

    async def get_live(self, player_id: PlayerID, /) -> list[GradingSubmission]:
        """
        Return the submissions a player currently has at the grader.

        What occupies a slot. A finished submission the player has not
        claimed is still live and still listed: completion is
        `finishes_at` having passed, which is the caller's comparison
        and not a status of its own.

        Parameters
        ----------
        player_id : `PlayerID`
            The owning player.

        Returns
        -------
        `list[GradingSubmission]`
            The live submissions, oldest first, or an empty list.
        """
        return await self._fetch_where(
            GradingSubmission.player_id == player_id,
            GradingSubmission.status    == GradingStatus.SUBMITTED,
        )

    async def get_claims(
        self,
        player_id: PlayerID,
        /, *,
        limit:     int | None = None,
    ) -> list[GradingSubmission]:
        """
        Return the submissions a player has claimed, newest first.

        The player-facing history. Claims only: a cancelled submission
        is a card that was never graded, and the grade it rolled stays
        on the row and is never disclosed. There is no parameter here
        that would widen the filter.

        Ordered on `resolved_at` descending with `id` descending as the
        tiebreak, for the reason `HistoryLog` gives about ordering a
        log: two submissions claimed in one transaction share a
        timestamp to the microsecond but never an ID.

        Parameters
        ----------
        player_id : `PlayerID`
            The owning player.
        limit : `int` | `None`
            Maximum rows to return. None means every claim they have
            ever made.

        Returns
        -------
        `list[GradingSubmission]`
            The claimed submissions, newest first, or an empty list.
        """
        return await self._fetch_all(
            self._paginated(
                self._select()
                .where(
                    GradingSubmission.player_id == player_id,
                    GradingSubmission.status    == GradingStatus.CLAIMED,
                )
                .order_by(
                    GradingSubmission.resolved_at.desc(),
                    GradingSubmission.id.desc(),
                ),
                limit = limit,
            ),
        )

    async def get_submission(
        self,
        player_id:     PlayerID,
        submission_id: int,
        /, *,
        status:        GradingStatus | None = None,
    ) -> GradingSubmission | None:
        """
        Return one of a player's submissions by its ID.

        Scoped to the player, so an ID naming somebody else's row
        resolves to None rather than to that row.

        Parameters
        ----------
        player_id : `PlayerID`
            The owning player.
        submission_id : `int`
            The submission to read.
        status : `GradingStatus` | `None`
            Narrow to one status. Pass `SUBMITTED` to resolve only a
            row that can still be claimed or cancelled; `None` skips
            the filter.

        Returns
        -------
        `GradingSubmission` | `None`
            The matching submission, or None when the player holds no
            such row in that state.
        """
        return await self._fetch_one(
            self._select().where(
                GradingSubmission.id        == submission_id,
                GradingSubmission.player_id == player_id,
                *self._eq(GradingSubmission.status, status),
            ),
        )

    async def get_unnotified(
        self,
        /, *,
        limit: int | None = None,
    ) -> list[GradingSubmission]:
        """
        Return every finished submission nobody has been told about.

        The sweep's read, and the only one here that spans players: a
        live row whose `finishes_at` has passed and whose
        `notified_at` is still NULL. Oldest first, so a capped sweep
        takes the longest-waiting rows rather than an arbitrary slice.

        Parameters
        ----------
        limit : `int` | `None`
            Most rows to return. None reads them all.

        Returns
        -------
        `list[GradingSubmission]`
            The rows awaiting their one announcement, or an empty list.
        """
        return await self._fetch_where(
            GradingSubmission.status      == GradingStatus.SUBMITTED,
            GradingSubmission.finishes_at <= datetime.now(UTC),
            GradingSubmission.notified_at.is_(None),
            limit = limit,
        )

    # ── Mutate ────────────────────────────────────────────────────────────────

    async def resolve(
        self,
        submission: GradingSubmission,
        status:     GradingStatus,
        /,
    ) -> GradingSubmission:
        """
        End a live submission, stamping when it ended.

        Writes the status and `resolved_at` together, because a
        resolved row with no timestamp and a timestamped row still
        reading `SUBMITTED` are both states nothing should be able to
        observe.

        Takes the row rather than its ID, because every caller has just
        read it in order to decide the transition was allowed, and a
        second read to apply it would be the same row again.

        Unflushed beyond the flush below, and sharing the caller's
        transaction, so a failure after this rolls the resolution back
        with whatever else the caller was doing.

        Parameters
        ----------
        submission : `GradingSubmission`
            The row to resolve. Expected to be `SUBMITTED`; passing a
            resolved row overwrites its ending rather than refusing,
            which is why callers filter on status when they read it.
        status : `GradingStatus`
            How it ended — `CLAIMED` or `CANCELLED`.

        Returns
        -------
        `GradingSubmission`
            The same row, resolved.
        """
        submission.status      = status
        submission.resolved_at = datetime.now(UTC)

        await self.session.flush()
        return submission

    async def mark_notified(
        self,
        submissions: Sequence[GradingSubmission],
        /,
    ) -> None:
        """
        Stamp when the player was told each wait was over.

        Written before anything is sent, and for every row handed over
        rather than only the ones that reached somebody, so a
        submission gets one announcement attempt and a closed DM is
        not retried on every sweep.

        Takes the rows rather than their IDs, because the caller has
        just read them in order to build the messages.

        Parameters
        ----------
        submissions : `Sequence[GradingSubmission]`
            The rows to stamp. An empty sequence writes nothing.
        """
        if not submissions:
            return

        now = datetime.now(UTC)

        for submission in submissions:
            submission.notified_at = now

        await self.session.flush()
