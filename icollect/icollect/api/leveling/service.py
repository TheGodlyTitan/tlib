from __future__ import annotations
from typing import TYPE_CHECKING

from lib.enums import (
    NotifyTarget,
    Setting,
    Unlock,
)
from database.repositories import (
    SettingRepository,
    UnlockRepository,
    LevelRepository,
)

from .curve import (
    xp_into_current_level,
    xp_for_next_level,
    calculate_level,
    MAX_LEVEL,
)
from .types import (
    PlayerProgression,
    NextUnlock,
    XPGrant,
)

if TYPE_CHECKING:
    from typing import Mapping
    from database.types import AsyncSession
    from lib.types import PlayerID


__all__ = (
    "LevelingService",
)


class LevelingService:
    """
    Read a player's standing on the level curve, and move them along
    it.

    The only writer of XP in the game, and not a pure reader: `load`
    inserts the unlock rows it finds missing, so the session it is
    given must commit for that to stick.
    """

    def __init__(
        self,
        session: AsyncSession,
        *,
        unlocks: Mapping[Unlock, int | None],
    ) -> None:
        self._curve = unlocks

        self._levels   = LevelRepository(session)
        self._unlocks  = UnlockRepository(session)
        self._settings = SettingRepository(session)

    # ── Reads ─────────────────────────────────────────────────────────────────

    async def load(self, player_id: PlayerID, /) -> PlayerProgression:
        """
        Gather one player's progression, granting any unlock they have
        reached and do not yet hold.

        Parameters
        ----------
        player_id : `PlayerID`
            The player to read. Must be registered — the unlock
            insert's foreign key rejects an ID with no account.

        Returns
        -------
        `PlayerProgression`
            Their standing. A player with no level record reads as
            level 1 with no XP.
        """
        total = await self._levels.get_xp(player_id)
        level = calculate_level(total)

        await self.ensure_unlocks(player_id, level)
        earned = await self._unlocks.get_earned(player_id)

        return PlayerProgression(
            level       = level,
            xp          = total,
            progress    = self.progress(total),
            is_max      = level >= MAX_LEVEL,
            unlocked    = frozenset(earned),
            next_unlock = self.next_unlock(earned),
        )

    @staticmethod
    def progress(total_xp: int, /) -> float:
        """
        Return how far through their current level a player is.

        Runs from 0.0 to 1.0, and is always 1.0 at `MAX_LEVEL`.
        """
        if calculate_level(total_xp) >= MAX_LEVEL:
            return 1.0

        required = xp_for_next_level(calculate_level(total_xp))
        return xp_into_current_level(total_xp) / required

    def next_unlock(self, earned: set[Unlock], /) -> NextUnlock | None:
        """
        Return the nearest unlock a player has not earned.

        Resolved against what they hold rather than against their
        level, so an unlock raised past them after they earned it is
        not offered back. One with a level of `None` is unreachable
        and skipped. Ties break on the unlock's own name.

        Returns
        -------
        `NextUnlock` | `None`
            The nearest one, or `None` when every unlock they do not
            hold is unreachable.
        """
        remaining = [
            (level, unlock)
            for unlock, level in self._curve.items()
            if level is not None and unlock not in earned
        ]

        if not remaining:
            return None

        def nearest(pair: tuple[int, Unlock]) -> tuple[int, str]:
            level, unlock = pair
            return level, unlock.value

        level, unlock = min(remaining, key=nearest)
        return NextUnlock(unlock=unlock, level=level)

    async def level_up_target(self, player_id: PlayerID, /) -> NotifyTarget:
        """
        Return where this player wants to hear about a level they
        reached.

        Reads `Setting.LEVEL_UP_MESSAGES`, falling back to its default
        when the player has never set one. `OFF` means they want no
        message at all; where the other two put it is the cog's
        business, not this layer's.

        Returns
        -------
        `NotifyTarget`
            Their choice, never None.
        """
        return await self._settings.get_notify_target(
            player_id, Setting.LEVEL_UP_MESSAGES,
        )

    # ── Writes ────────────────────────────────────────────────────────────────

    async def grant_xp(
        self,
        player_id: PlayerID,
        amount:    int,
    ) -> XPGrant:
        """
        Credit a player with XP, and record anything it earned them.

        Stamps the level-up timestamp and grants the new level's
        unlocks, but only when the grant crosses a threshold.

        Parameters
        ----------
        amount : `int`
            XP to add, as a positive magnitude. Zero or less is
            accepted and writes nothing.
        """
        if amount <= 0:
            total = await self._levels.get_xp(player_id)
            return XPGrant(total_xp=total, level=calculate_level(total))

        before = calculate_level(await self._levels.get_xp(player_id))
        total  = await self._levels.add_xp(player_id, amount)
        after  = calculate_level(total)

        if after == before:
            return XPGrant(total_xp=total, level=after)

        await self._levels.mark_level_up(player_id)
        unlocked = await self.ensure_unlocks(player_id, after)

        return XPGrant(
            total_xp    = total,
            level       = after,
            levelled_up = True,
            unlocked    = unlocked,
        )

    async def ensure_unlocks(
        self,
        player_id: PlayerID,
        level:     int,
        /,
    ) -> list[Unlock]:
        """
        Grant every unlock at or below `level` the player does not
        already hold.

        Idempotent, and the only path that writes `player_unlocks`. An
        unlock whose level is `None` is never granted, and no row is
        ever removed: raising a level changes who gains the unlock
        next, never who keeps it.

        Parameters
        ----------
        player_id : `PlayerID`
            The player to credit. Must be registered — the foreign key
            rejects an ID with no account.

        Returns
        -------
        `list[Unlock]`
            What this call granted, in curve order. Empty when they
            already held everything they have reached.
        """
        earned = await self._unlocks.get_earned(player_id)

        owed = [
            unlock
            for _, unlock in sorted(
                (at, unlock)
                for unlock, at in self._curve.items()
                if at is not None and at <= level and unlock not in earned
            )
        ]

        if owed:
            await self._unlocks.grant(player_id, owed)

        return owed
