from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    ClassVar,
)

from sqlalchemy.dialects.sqlite import insert
from sqlalchemy import select

from ...models import PlayerUnlock

from .repository import PlayerStateRepository

if TYPE_CHECKING:
    from typing import Collection
    from lib.enums import Unlock
    from lib.types import PlayerID


__all__ = (
    "UnlockRepository",
)


class UnlockRepository(
    PlayerStateRepository[PlayerUnlock]
):
    """
    Data access layer for PlayerUnlock models — the features a player
    has earned, one row each.

    Keyed on `(player_id, unlock)`, so the player's ID is the leading
    half of the key rather than the whole of it. `_get_for` would raise
    `MultipleResultsFound` the moment a player held two; `get_unlocks`
    is the read instead.

    Append only
    -----------
    There is no method here that removes a row, and that is the point
    rather than an omission. An unlock is permanent: the levels in
    `leveling.yml` are placeholders and raising one must not take a
    feature back off a player who already passed it. `clear` is
    inherited from the tier for resetting one player in admin tooling
    and tests, and no game path calls it.

    `grant` is therefore `DO NOTHING` on conflict rather than an
    upsert. A row that already exists is already correct — rewriting it
    would move `created_at`, which is the only record of when the
    unlock was earned.

    No business logic. Which unlock sits at which level, and whether a
    player has reached it, belong to the service.
    """

    MODEL: ClassVar[type[PlayerUnlock]] = PlayerUnlock

    # Oldest first, so a list reads in the order the player earned it.
    # `unlock` breaks the tie because one reconcile writes several rows
    # in the same instant and `created_at` alone would order them
    # arbitrarily between renders.
    ORDER_BY: ClassVar[tuple[str, ...]] = ("created_at", "unlock")

    # ── Retrieve ──────────────────────────────────────────────────────────────

    async def get_unlocks(self, player_id: PlayerID, /) -> list[PlayerUnlock]:
        """
        Return every unlock a player has earned.

        Parameters
        ----------
        player_id : `PlayerID`
            The owning player.

        Returns
        -------
        `list[PlayerUnlock]`
            The player's unlocks, oldest first, or an empty list if
            they have none.
        """
        query = self._select().where(self._player_key == player_id)
        return await self._fetch_all(self._ordered(query))

    async def get_earned(self, player_id: PlayerID, /) -> set[Unlock]:
        """
        Return which unlocks a player holds, as a set.

        Reads the column rather than the rows, for the common case of
        wanting membership. A player with no rows holds nothing, which
        is the same statement as having no record.

        Parameters
        ----------
        player_id : `PlayerID`
            The owning player.

        Returns
        -------
        `set[Unlock]`
            The unlocks earned, or an empty set.
        """
        result = await self.session.execute(
            select(PlayerUnlock.unlock)
            .where(PlayerUnlock.player_id == player_id)
        )
        return set(result.scalars())

    # ── Grant ─────────────────────────────────────────────────────────────────

    async def grant(
        self,
        player_id: PlayerID,
        unlocks:   Collection[Unlock],
        /,
    ) -> None:
        """
        Record that a player has earned each of these unlocks.

        Does nothing for one they already hold — the existing row
        carries when it was earned, and rewriting it would move that
        timestamp to now. Granting an unlock twice is therefore safe,
        which is what lets the caller reconcile on every read without
        checking first.

        Unflushed and on the caller's transaction, like every other
        write here.

        Parameters
        ----------
        player_id : `PlayerID`
            The player to credit. Must be a registered player — the
            foreign key rejects an ID with no account.
        unlocks : `Collection[Unlock]`
            The unlocks to record. Empty writes nothing.
        """
        if not unlocks:
            return

        await self.session.execute(
            insert(PlayerUnlock)
            .values([
                dict(player_id=int(player_id), unlock=unlock)
                for unlock in unlocks
            ])
            .on_conflict_do_nothing(index_elements=self._primary_key)
        )
