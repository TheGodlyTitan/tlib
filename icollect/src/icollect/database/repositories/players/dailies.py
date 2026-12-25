from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    ClassVar,
)

from sqlalchemy import (
    select,
    func,
)

from ...models import DailyClaim

from .repository import PlayerStateRepository

if TYPE_CHECKING:
    from datetime import date
    from lib.types import PlayerID


__all__ = (
    "DailyRepository",
)


class DailyRepository(
    PlayerStateRepository[DailyClaim]
):
    """
    Data access layer for DailyClaim models — which days a player
    claimed the daily reward, and the streak each claim reached.

    Keyed on `(player_id, claimed_on)`, so the player's ID is the
    leading half of the key rather than the whole of it. `_get_for`
    would raise `MultipleResultsFound` on the second claim a player
    ever made, and no caller wants one row by player anyway: a board
    reads the latest claim, the current month's claims, and the
    lifetime count.

    `record_claim` inserts, and deliberately does not upsert. Every
    other write on this tier is an upsert because a missing row is the
    zero value; here a row already present means the player has
    claimed that day, and the primary key refusing the second insert is
    the guarantee that they are paid once. Two overlapping sessions can
    both read "no claim today", so a check cannot be that guarantee.

    The lifetime count is `count_for`, inherited. It counts the rows
    this repository holds for a player, which is what "how many
    dailies has this player claimed" asks.

    No business logic. Which day is today, when a streak continues and
    what a claim pays all belong to the service.
    """

    MODEL: ClassVar[type[DailyClaim]] = DailyClaim

    # Newest first, so the latest claim is the first row of an
    # unwindowed read and a month's claims come back in the order a
    # reader of a log expects.
    ORDER_BY: ClassVar[tuple[str, ...]] = ("claimed_on",)

    ORDER_DESC: ClassVar[bool] = True

    # ── Record ────────────────────────────────────────────────────────────────

    async def record_claim(
        self,
        player_id: PlayerID,
        /,
        *,
        on:        date,
        streak:    int,
    ) -> None:
        """
        Write a player's claim for a day.

        Flushed, so a second claim for the same day fails here rather
        than at the caller's commit. Still on the caller's transaction:
        the claim and whatever it paid land together or neither does.

        Parameters
        ----------
        player_id : `PlayerID`
            Whose claim it is. Must be a registered player, since the
            foreign key rejects an ID with no account.
        on : `date`
            The UTC day being claimed.
        streak : `int`
            The run length this claim reaches, at least 1.
        """
        self.session.add(DailyClaim(
            player_id  = int(player_id),
            claimed_on = on,
            streak     = streak,
        ))
        await self.session.flush()

    # ── Retrieve ──────────────────────────────────────────────────────────────

    async def get_latest(self, player_id: PlayerID, /) -> DailyClaim | None:
        """
        Return a player's most recent claim.

        Parameters
        ----------
        player_id : `PlayerID`
            Whose claims to read.

        Returns
        -------
        `DailyClaim` | `None`
            The claim with the latest `claimed_on`, or None for a
            player who has never claimed.
        """
        rows = await self._fetch_where(
            self._player_key == player_id,
            limit = 1,
        )
        return rows[0] if rows else None

    async def get_claims_between(
        self,
        player_id: PlayerID,
        /,
        *,
        start:     date,
        end:       date,
    ) -> list[DailyClaim]:
        """
        Return a player's claims falling in a span of days.

        Both bounds are inclusive, so a calendar month is its own first
        and last day rather than the first of the next.

        Parameters
        ----------
        player_id : `PlayerID`
            Whose claims to read.
        start : `date`
            The earliest day to include.
        end : `date`
            The latest day to include.

        Returns
        -------
        `list[DailyClaim]`
            The claims inside the span, newest first, or an empty list
            if the player claimed on none of those days.
        """
        return await self._fetch_where(
            self._player_key == player_id,
            DailyClaim.claimed_on >= start,
            DailyClaim.claimed_on <= end,
        )

    async def get_longest_streak(self, player_id: PlayerID, /) -> int:
        """
        Return the highest streak any of a player's claims reached.

        Every claim stores the run length it reached, so the record is
        the largest of them and the database takes the maximum rather
        than a reader walking the log. Aggregated here for the same
        reason `total_balance` is: one integer back instead of one row
        per claim.

        Parameters
        ----------
        player_id : `PlayerID`
            Whose claims to read.

        Returns
        -------
        `int`
            The longest run, or 0 for a player who has never claimed.
        """
        result = await self.session.execute(
            select(func.coalesce(func.max(DailyClaim.streak), 0))
            .where(self._player_key == player_id)
        )
        return result.scalar_one()
