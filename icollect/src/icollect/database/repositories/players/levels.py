from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    ClassVar,
)

from sqlalchemy import (
    select,
    update,
    func,
)

from database.models import PlayerLevel

from .repository import PlayerStateRepository

if TYPE_CHECKING:
    from datetime import datetime
    from lib.types import PlayerID


__all__ = (
    "LevelRepository",
)


class LevelRepository(
    PlayerStateRepository[PlayerLevel]
):
    """
    Data access layer for PlayerLevel models — one row per player,
    holding their total XP.

    Only XP is stored
    -----------------
    `PlayerLevel` has no `level` column, and no longer a `level`
    property either: a level is what `api.leveling.calculate_level`
    says a total of XP is worth, resolved by the service stratum on
    read. That is why there is no `set_level` here — the previous
    version of this repository had one, and it wrote to a column that
    does not exist, which would have failed the moment anything called
    it. The only way to change a player's level is to change their XP.

    `last_level_up` is the exception: it records when a level-up happened,
    which XP alone cannot say. Whether a given XP grant crossed a
    threshold is the progression service's comparison to make — it reads
    the level before, grants, reads the level after, and calls
    `mark_level_up` if they differ.

    Rows are created on demand
    --------------------------
    `PlayerRepository.register` writes this row, so in practice it is
    always there. `add_xp` upserts anyway, so a player predating that
    guarantee — or one whose row was cleared — earns XP rather than
    silently losing it to an `UPDATE` that matched nothing, which is what
    the previous version did.

    No business logic — raw data access only.
    """

    MODEL: ClassVar[type[PlayerLevel]] = PlayerLevel

    # ── Retrieve ──────────────────────────────────────────────────────────────

    async def get_level(self, player_id: PlayerID, /) -> PlayerLevel | None:
        """
        Return a player's level record.

        Parameters
        ----------
        player_id : `PlayerID`
            The owning player.

        Returns
        -------
        `PlayerLevel` | `None`
            The record as the database now holds it — refreshed, so a
            record this session has already granted XP to reads back with
            the new total rather than the one the identity map remembers.
        """
        return await self._get_for(player_id)

    async def get_xp(self, player_id: PlayerID, /) -> int:
        """
        Return a player's total XP.

        Reads the column rather than the row, for the common case of
        wanting the number — and treats a missing row as zero XP, which
        is the same statement.

        Parameters
        ----------
        player_id : `PlayerID`
            The owning player.

        Returns
        -------
        `int`
            Total accumulated XP, or 0 if the player has no record.
        """
        result = await self.session.execute(
            select(PlayerLevel.total_xp)
            .where(PlayerLevel.player_id == player_id)
        )
        return result.scalar_one_or_none() or 0

    # ── Progress ──────────────────────────────────────────────────────────────

    async def add_xp(
        self,
        player_id: PlayerID,
        amount:    int,
    ) -> int:
        """
        Add XP to a player's total, creating their record if they have
        none.

        Returns the new total rather than the record, because the record
        an upsert hands back is the one already in the session — with its
        pre-upsert value. Use `get_level` for the refreshed row; it
        re-reads deliberately.

        Parameters
        ----------
        player_id : `PlayerID`
            The player to credit.
        amount : `int`
            XP to add, as a positive magnitude.

        Returns
        -------
        `int`
            Total XP after the grant.
        """
        return await self._upsert(
            dict(player_id=player_id, total_xp=amount),
            on_conflict = {"total_xp": PlayerLevel.total_xp + amount},
            returning   = PlayerLevel.total_xp,
        )

    async def set_xp(
        self,
        player_id: PlayerID,
        amount:    int,
    ) -> int:
        """
        Set a player's total XP to an exact value.

        Admin and test tooling — the normal path is `add_xp`. Setting XP
        sets the derived level with it, which is the point: there is no
        way to place a player at a level without placing their XP there
        too.

        Parameters
        ----------
        player_id : `PlayerID`
            The player to write.
        amount : `int`
            The exact total XP. Must be non-negative —
            `ck_player_levels_total_xp_non_negative` rejects anything
            else.

        Returns
        -------
        `int`
            Total XP after the write.
        """
        return await self._upsert(
            dict(player_id=player_id, total_xp=amount),
            on_conflict = {"total_xp": amount},
            returning   = PlayerLevel.total_xp,
        )

    async def mark_level_up(
        self,
        player_id: PlayerID,
        /, *,
        at:        datetime | None = None,
    ) -> None:
        """
        Stamp when a player last levelled up.

        Does not create a missing row: a level-up presupposes the XP that
        caused it, so there is nothing sensible to record against a player
        with no record at all.

        Parameters
        ----------
        player_id : `PlayerID`
            The player who levelled up.
        at : `datetime` | `None`
            When it happened. None uses the database's own clock, which
            keeps the value consistent with every other timestamp in the
            schema.
        """
        await self.session.execute(
            update(PlayerLevel)
            .where(PlayerLevel.player_id == player_id)
            .values(last_level_up=at if at is not None else func.now())
        )

    # ── Leaderboard ───────────────────────────────────────────────────────────

    async def get_top(self, *, limit: int = 10) -> list[PlayerLevel]:
        """
        Return the highest-XP players, most XP first.

        Ordered by XP rather than by the derived level, which is both
        equivalent — the level curve is monotonic in XP — and the only
        one of the two the database can sort on.

        Parameters
        ----------
        limit : `int`
            Maximum records to return. Defaults to 10.

        Returns
        -------
        `list[PlayerLevel]`
            Matching records, highest XP first, or an empty list.
        """
        return await self._fetch_all(
            self._select()
            .order_by(PlayerLevel.total_xp.desc())
            .limit(limit)
        )
