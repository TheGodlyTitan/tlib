from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    ClassVar,
)

from sqlalchemy.dialects.sqlite import insert
from sqlalchemy import select

from ...models import PlayerStat

from .repository import PlayerStateRepository

if TYPE_CHECKING:
    from typing import (
        Collection,
        Mapping,
    )
    from lib.enums import AchievementStat
    from lib.types import PlayerID


__all__ = (
    "StatRepository",
)


class StatRepository(
    PlayerStateRepository[PlayerStat]
):
    """
    Data access layer for PlayerStat models: the counters a player's
    achievements are judged on, one row per counter they have moved.

    Keyed on `(player_id, stat)`, so the player's ID is the leading
    half of the key rather than the whole of it. `_get_for` would raise
    `MultipleResultsFound` the moment a player held two.

    Rows are created on demand
    --------------------------
    `add_stats` is an upsert, so the first draw of a rare creates
    `DRAWS_RARE` at 1 and every later one adds to it, and the caller
    cannot tell which happened. `get_stat` therefore returns 0 for a
    counter the player has no row for: a missing row and a zero count
    are the same statement about the world.

    One statement per bump
    ----------------------
    A draw moves two counters, the total and the rarity bucket, and
    both go in one `INSERT ... ON CONFLICT`, reading each row's own
    increment back out of `excluded`. A draw is the most frequent event
    in the game, so the bump it adds to the draw's transaction is one
    statement rather than one per counter.

    No business logic. Which counter an achievement reads, and what
    target it compares against, belong to the service.
    """

    MODEL: ClassVar[type[PlayerStat]] = PlayerStat

    # ── Retrieve ──────────────────────────────────────────────────────────────

    async def get_stat(
        self,
        player_id: PlayerID,
        stat:      AchievementStat,
        /,
    ) -> int:
        """
        Return one of a player's counters.

        Parameters
        ----------
        player_id : `PlayerID`
            The owning player.
        stat : `AchievementStat`
            The counter to read.

        Returns
        -------
        `int`
            The count, or 0 if the player holds no row for it.
        """
        result = await self.session.execute(
            select(PlayerStat.value)
            .where(PlayerStat.player_id == player_id, PlayerStat.stat == stat)
        )
        return result.scalar_one_or_none() or 0

    async def get_stats(
        self,
        player_id: PlayerID,
        stats:     Collection[AchievementStat],
        /,
    ) -> dict[AchievementStat, int]:
        """
        Read several of a player's counters at once, zero-filled.

        One statement for however many counters are asked about,
        because an evaluation reads every counter its candidates name
        and twelve ladders on disk read one between them.

        Parameters
        ----------
        player_id : `PlayerID`
            The owning player.
        stats : `Collection[AchievementStat]`
            The counters to read. Empty reads nothing.

        Returns
        -------
        `dict[AchievementStat, int]`
            One entry per counter asked about, 0 for any the player
            holds no row for. Nothing is returned for a counter that
            was not asked about.
        """
        if not stats:
            return {}

        result = await self.session.execute(
            select(PlayerStat.stat, PlayerStat.value)
            .where(
                PlayerStat.player_id == player_id,
                *self._in(PlayerStat.stat, stats),
            ),
        )
        held = dict(result.all())

        return {stat: held.get(stat, 0) for stat in stats}

    # ── Bump ──────────────────────────────────────────────────────────────────

    async def add_stats(
        self,
        player_id: PlayerID,
        amounts:   Mapping[AchievementStat, int],
        /,
    ) -> None:
        """
        Add to several of a player's counters, creating any row they
        hold none for.

        Unflushed and on the caller's transaction, like every other
        write here; a counter moves with the action it counts or not at
        all.

        Parameters
        ----------
        player_id : `PlayerID`
            The player to credit. Must be a registered player: the
            foreign key rejects an ID with no account.
        amounts : `Mapping[AchievementStat, int]`
            Counter to the amount to add. Empty writes nothing.
        """
        if not amounts:
            return

        statement = insert(PlayerStat).values([
            dict(player_id=int(player_id), stat=stat, value=amount)
            for stat, amount in amounts.items()
        ])

        await self.session.execute(
            statement.on_conflict_do_update(
                index_elements = self._primary_key,
                set_           = self._touched({
                    "value": PlayerStat.value + statement.excluded.value,
                }),
            )
        )

    async def set_stats(
        self,
        player_id: PlayerID,
        values:    Mapping[AchievementStat, int],
        /,
    ) -> None:
        """
        Write several of a player's counters, whatever they held
        before.

        For a counter that is not a running total. A streak is broken
        by the action that fails it, and `add_stats` can only move one
        upwards, so the reset is a write of the figure rather than an
        increment of it.

        Parameters
        ----------
        player_id : `PlayerID`
            The player whose counters these are. Must be a registered
            player: the foreign key rejects an ID with no account.
        values : `Mapping[AchievementStat, int]`
            Counter to the figure to write. Empty writes nothing.
        """
        if not values:
            return

        statement = insert(PlayerStat).values([
            dict(player_id=int(player_id), stat=stat, value=value)
            for stat, value in values.items()
        ])

        await self.session.execute(
            statement.on_conflict_do_update(
                index_elements = self._primary_key,
                set_           = self._touched({
                    "value": statement.excluded.value,
                }),
            ),
        )
