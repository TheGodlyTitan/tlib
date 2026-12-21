from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    ClassVar,
)

from sqlalchemy import (
    select,
    delete,
)

from database.models import BannedPlayer

from .repository import PlayerStateRepository

if TYPE_CHECKING:
    from lib.types import PlayerID


__all__ = (
    "BanRepository",
)


class BanRepository(
    PlayerStateRepository[BannedPlayer]
):
    """
    Data access layer for BannedPlayer models — the record that a Discord
    user may not use the bot.

    Deliberately not a player's state
    ---------------------------------
    A ban is keyed on a Discord ID the way every other table here is, but
    it is the one row in this package with no foreign key to `players` and
    no cascade behind it. That is the whole point: an account can be
    deleted and purged outright while its ban record stands, so
    re-registering under the same Discord ID does not launder it. A ban
    can also exist for an ID that has never registered at all, which is
    how a pre-emptive ban works.

    So `player_id` here names a Discord user, not a row in `players`, and
    nothing in this repository may assume the player exists. `exists`,
    inherited from `PlayerStateRepository`, is `is_banned` by another
    name — the alias below is the one to reach for, because it says what
    the answer means.

    Re-banning is an update
    -----------------------
    `ban` upserts, so banning an already-banned ID revises the reason and
    the issuing admin rather than failing on the primary key. An admin
    correcting a reason should not have to unban first, and a second ban
    for a fresh offence is the same row with a new explanation.

    No business logic — raw data access only. Who may issue a ban, and
    what a banned player is prevented from doing, belong to the moderation
    and account services.
    """

    MODEL: ClassVar[type[BannedPlayer]] = BannedPlayer

    # Ban order — the newest bans are what a moderation listing wants
    # first, so reads here run newest-first unlike the rest of the
    # package.
    ORDER_BY:   ClassVar[tuple[str, ...]] = ("created_at",)
    ORDER_DESC: ClassVar[bool] = True

    # ── Retrieve ──────────────────────────────────────────────────────────────

    async def is_banned(self, player_id: PlayerID, /) -> bool:
        """
        Return whether a Discord ID is banned.

        The cheap check every gate wants — a count, not a row, since the
        reason is only needed once the answer is yes.

        Parameters
        ----------
        player_id : `PlayerID`
            The Discord user ID to check.

        Returns
        -------
        `bool`
            True if a ban record exists for that ID.
        """
        return await self.exists(player_id)

    async def get_ban(self, player_id: PlayerID, /) -> BannedPlayer | None:
        """
        Return the ban record for a Discord ID.

        Parameters
        ----------
        player_id : `PlayerID`
            The Discord user ID to read.

        Returns
        -------
        `BannedPlayer` | `None`
            The record as the database now holds it, refreshed — so a ban
            revised in this session reads back with its new reason — or
            None if the ID is not banned.
        """
        return await self._get_for(player_id)

    async def get_bans(
        self,
        *,
        banned_by: PlayerID | None = None,
        limit:     int | None = None,
        offset:    int | None = None,
    ) -> list[BannedPlayer]:
        """
        Return ban records, newest first.

        Parameters
        ----------
        banned_by : `PlayerID` | `None`
            Scope to bans issued by one admin. None spans every admin.
        limit : `int` | `None`
            Maximum records to return. None means every match.
        offset : `int` | `None`
            Records to skip first, for paging.

        Returns
        -------
        `list[BannedPlayer]`
            Matching records, newest first, or an empty list.
        """
        return await self._fetch_where(
            *self._eq(BannedPlayer.banned_by, banned_by),
            limit  = limit,
            offset = offset,
        )

    async def get_banned_ids(self) -> set[PlayerID]:
        """
        Return every banned Discord ID.

        Reads the key column alone — a gate that wants to hold the whole
        ban list in memory wants the IDs, not the reasons.

        Returns
        -------
        `set[PlayerID]`
            The banned IDs, or an empty set.
        """
        result = await self.session.execute(select(BannedPlayer.player_id))
        return set(result.scalars().all())

    # ── Mutate ────────────────────────────────────────────────────────────────

    async def ban(
        self,
        player_id: PlayerID,
        /, *,
        reason:    str,
        banned_by: PlayerID,
    ) -> BannedPlayer:
        """
        Ban a Discord ID, or revise an existing ban.

        Parameters
        ----------
        player_id : `PlayerID`
            The Discord user ID to ban. Need not be a registered player.
        reason : `str`
            Why they were banned.
        banned_by : `PlayerID`
            The admin issuing the ban.

        Returns
        -------
        `BannedPlayer`
            The ban record as the database now holds it.
        """
        await self._upsert(
            dict(player_id=player_id, reason=reason, banned_by=banned_by),
            on_conflict = {"reason": reason, "banned_by": banned_by},
            returning   = BannedPlayer.player_id,
        )
        # Re-read rather than returning the upsert's row: on the conflict
        # path `RETURNING <entity>` hands back the instance the session
        # already holds, with its pre-upsert reason.
        return await self.get_ban(player_id)

    async def unban(self, player_id: PlayerID, /) -> bool:
        """
        Lift a ban.

        Parameters
        ----------
        player_id : `PlayerID`
            The Discord user ID to unban.

        Returns
        -------
        `bool`
            True if a ban was lifted, False if the ID was not banned —
            so a caller can tell "unbanned" from "was never banned"
            without a read first.
        """
        result = await self.session.execute(
            delete(BannedPlayer).where(BannedPlayer.player_id == player_id)
        )
        return result.rowcount > 0

    # ── Counts ────────────────────────────────────────────────────────────────

    async def count_bans(self, *, banned_by: PlayerID | None = None) -> int:
        """
        Return how many bans are in force.

        Parameters
        ----------
        banned_by : `PlayerID` | `None`
            Scope to bans issued by one admin. None counts every ban.

        Returns
        -------
        `int`
            The count.
        """
        return await self._count(*self._eq(BannedPlayer.banned_by, banned_by))
