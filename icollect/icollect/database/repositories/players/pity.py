from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    ClassVar,
)

from sqlalchemy import (
    select,
    update,
)

from database.models import PlayerPity

from .repository import PlayerStateRepository

if TYPE_CHECKING:
    from lib.types import PlayerID


__all__ = (
    "PityRepository",
)


class PityRepository(
    PlayerStateRepository[PlayerPity]
):
    """
    Data access layer for PlayerPity models — one row per player, holding
    the current pity streak for the draw system.

    The counter is read before every single draw and written after it, so
    both sides are one statement: `increment_pity` upserts and returns the
    new count in one round trip rather than writing and then re-reading.

    A missing row is a streak of zero, which is what makes `reset_pity` a
    plain `UPDATE` with nothing to upsert — a player with no row is already
    at zero, and writing one to say so would be a row that means nothing.

    No business logic — raw data access only. What the threshold is, which
    rarities count toward it, and whether a given draw increments or resets
    all belong to the draw service.
    """

    MODEL: ClassVar[type[PlayerPity]] = PlayerPity

    # ── Retrieve ──────────────────────────────────────────────────────────────

    async def get_pity(self, player_id: PlayerID, /) -> int:
        """
        Return a player's current pity count.

        Parameters
        ----------
        player_id : `PlayerID`
            The owning player.

        Returns
        -------
        `int`
            The count, or 0 if the player has no record.
        """
        result = await self.session.execute(
            select(PlayerPity.count).where(PlayerPity.player_id == player_id)
        )
        return result.scalar_one_or_none() or 0

    async def get_counter(self, player_id: PlayerID, /) -> PlayerPity | None:
        """
        Return a player's pity record.

        The row rather than the number, for the cases that want its
        timestamps — how long a streak has been running.

        Parameters
        ----------
        player_id : `PlayerID`
            The owning player.

        Returns
        -------
        `PlayerPity` | `None`
            The record as the database now holds it, refreshed — or None if
            the player has none.
        """
        return await self._get_for(player_id)

    # ── Mutate ────────────────────────────────────────────────────────────────

    async def increment_pity(
        self,
        player_id: PlayerID,
        /, *,
        amount:    int = 1,
    ) -> int:
        """
        Advance a player's pity streak, creating their record if they
        have none.

        Parameters
        ----------
        player_id : `PlayerID`
            The player whose streak advances.
        amount : `int`
            How far to advance. Defaults to 1 — a draw is one step.

        Returns
        -------
        `int`
            The count after the increment.
        """
        return await self._upsert(
            dict(player_id=player_id, count=amount),
            on_conflict = {"count": PlayerPity.count + amount},
            returning   = PlayerPity.count,
        )

    async def reset_pity(self, player_id: PlayerID, /) -> None:
        """
        Reset a player's pity streak to zero.

        A no-op for a player with no record, deliberately: they are
        already at zero, and creating a row to state that would be a row
        that carries no information.

        Parameters
        ----------
        player_id : `PlayerID`
            The player whose streak resets.
        """
        await self.session.execute(
            update(PlayerPity)
            .where(PlayerPity.player_id == player_id)
            .values(count=0)
        )

    async def set_pity(
        self,
        player_id: PlayerID,
        count:     int,
    ) -> int:
        """
        Set a player's pity streak to an exact value, creating their
        record if they have none.

        Admin and test tooling — the normal paths are `increment_pity` and
        `reset_pity`.

        Parameters
        ----------
        player_id : `PlayerID`
            The player to write.
        count : `int`
            The exact count.

        Returns
        -------
        `int`
            The count after the write.
        """
        return await self._upsert(
            dict(player_id=player_id, count=count),
            on_conflict = {"count": count},
            returning   = PlayerPity.count,
        )
