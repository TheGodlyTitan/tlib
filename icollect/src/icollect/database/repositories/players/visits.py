from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    ClassVar,
)

from ...models import ProfileVisit

from .repository import PlayerStateRepository

if TYPE_CHECKING:
    from datetime import date
    from lib.types import PlayerID


__all__ = (
    "VisitRepository",
)


class VisitRepository(
    PlayerStateRepository[ProfileVisit]
):
    """
    Data access layer for ProfileVisit models — who last looked at a
    player's profile, and on which day.

    Keyed on `(player_id, visitor_id)`, so the owner's ID is the leading
    half of the key rather than the whole of it. `_get_for` would raise
    `MultipleResultsFound` the moment a profile had two visitors, and no
    caller wants the rows anyway: the figure a profile shows is
    `count_visitors_on`.

    `record_visit` upserts, so a visitor who opens the same profile
    three times in a day leaves one row with today's date on it. Making
    the count unique is therefore the primary key's job rather than a
    `DISTINCT` in the read.

    No business logic. Whether a self-view counts as a visit, and which
    day "today" is, belong to the service.
    """

    MODEL: ClassVar[type[ProfileVisit]] = ProfileVisit

    # ── Record ────────────────────────────────────────────────────────────────

    async def record_visit(
        self,
        player_id:  PlayerID,
        visitor_id: PlayerID,
        /,
        *,
        on:         date,
    ) -> None:
        """
        Record that a visitor looked at a player's profile on a day.

        Rewrites the pair's existing row rather than adding one, so
        calling this on every view is safe and is how the count stays
        one row per visitor.

        Unflushed and on the caller's transaction, like every other
        write here.

        Parameters
        ----------
        player_id : `PlayerID`
            The profile's owner. Must be a registered player — the
            foreign key rejects an ID with no account.
        visitor_id : `PlayerID`
            The player who looked. Needs no account.
        on : `date`
            The day of the visit.
        """
        await self._upsert(
            values = dict(
                player_id  = int(player_id),
                visitor_id = int(visitor_id),
                visited_on = on,
            ),
            on_conflict = dict(visited_on=on),
            returning   = ProfileVisit.visited_on,
        )

    # ── Retrieve ──────────────────────────────────────────────────────────────

    async def count_visitors_on(
        self,
        player_id: PlayerID,
        /,
        *,
        on:        date,
    ) -> int:
        """
        Return how many different players looked at a profile on a day.

        Parameters
        ----------
        player_id : `PlayerID`
            The profile's owner.
        on : `date`
            The day to count.

        Returns
        -------
        `int`
            The visitor count, or 0 for a profile nobody opened that
            day.
        """
        return await self._count(
            self._player_key == player_id,
            ProfileVisit.visited_on == on,
        )
