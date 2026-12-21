from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    ClassVar,
)

from sqlalchemy.dialects.sqlite import insert
from sqlalchemy import select

from ...models import PlayerAchievement

from .repository import PlayerStateRepository

if TYPE_CHECKING:
    from typing import Collection
    from lib.types import PlayerID


__all__ = (
    "AchievementRepository",
)


class AchievementRepository(
    PlayerStateRepository[PlayerAchievement]
):
    """
    Data access layer for PlayerAchievement models: the achievements a
    player has earned, one row each.

    Keyed on `(player_id, achievement_id)`, so the player's ID is the
    leading half of the key rather than the whole of it. `_get_for`
    would raise `MultipleResultsFound` the moment a player held two;
    `get_earned` is the read instead.

    Append only
    -----------
    There is no method here that removes a row, and that is the point
    rather than an omission. An achievement is permanent: the targets
    in `achievements.yml` are content and raising one must not take an
    achievement back off a player who already passed it. `clear` is
    inherited from the tier for resetting one player in admin tooling
    and tests, and no game path calls it.

    `grant` is therefore `DO NOTHING` on conflict rather than an
    upsert. A row that already exists is already correct, and rewriting
    it would move `created_at`, which is the only record of when the
    achievement was earned.

    No business logic. Which trigger a definition carries, and whether
    a player satisfies it, belong to the service.
    """

    MODEL: ClassVar[type[PlayerAchievement]] = PlayerAchievement

    # Oldest first, so a list reads in the order the player earned it.
    # `achievement_id` breaks the tie because one evaluation can grant
    # several rows in the same instant and `created_at` alone would
    # order them arbitrarily between renders, the way `UnlockRepository`
    # already has to.
    ORDER_BY: ClassVar[tuple[str, ...]] = ("created_at", "achievement_id")

    # ── Retrieve ──────────────────────────────────────────────────────────────

    async def get_achievements(
        self,
        player_id: PlayerID,
        /,
    ) -> list[PlayerAchievement]:
        """
        Return every achievement a player has earned, as rows.

        The rows rather than the ids, because the page shows when each
        was earned and `get_earned` drops that. A row here can name a
        definition the YAML no longer carries; see `PlayerAchievement`.

        Parameters
        ----------
        player_id : `PlayerID`
            The owning player.

        Returns
        -------
        `list[PlayerAchievement]`
            Their achievements, oldest first, or an empty list.
        """
        query = self._select().where(self._player_key == player_id)
        return await self._fetch_all(self._ordered(query))

    async def get_earned(self, player_id: PlayerID, /) -> set[str]:
        """
        Return which achievements a player holds, as a set of ids.

        Reads the column rather than the rows, because every caller
        wants membership: evaluation subtracts this from the candidate
        set, and the page marks the entries it contains. A player with
        no rows holds nothing, which is the same statement as having no
        record.

        An id here can name a definition the YAML no longer carries.
        See `PlayerAchievement`.

        Parameters
        ----------
        player_id : `PlayerID`
            The owning player.

        Returns
        -------
        `set[str]`
            The achievement ids earned, or an empty set.
        """
        result = await self.session.execute(
            select(PlayerAchievement.achievement_id)
            .where(PlayerAchievement.player_id == player_id)
        )
        return set(result.scalars())

    # ── Grant ─────────────────────────────────────────────────────────────────

    async def grant(
        self,
        player_id:       PlayerID,
        achievement_ids: Collection[str],
        /,
    ) -> None:
        """
        Record that a player has earned each of these achievements.

        Does nothing for one they already hold. The existing row
        carries when it was earned, and rewriting it would move that
        timestamp to now. Granting the same achievement twice is
        therefore safe, which is what lets a caller that raced itself
        write the same earning twice without a check.

        Unflushed and on the caller's transaction, like every other
        write here.

        Parameters
        ----------
        player_id : `PlayerID`
            The player to credit. Must be a registered player: the
            foreign key rejects an ID with no account.
        achievement_ids : `Collection[str]`
            The definition ids to record. Empty writes nothing.
        """
        if not achievement_ids:
            return

        await self.session.execute(
            insert(PlayerAchievement)
            .values([
                dict(player_id=int(player_id), achievement_id=achievement_id)
                for achievement_id in achievement_ids
            ])
            .on_conflict_do_nothing(index_elements=self._primary_key)
        )
