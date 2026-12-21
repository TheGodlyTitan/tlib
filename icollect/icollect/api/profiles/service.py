from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import (
    datetime,
    UTC,
)

from database.repositories import (
    DrawHistoryRepository,
    BalanceRepository,
    PlayerRepository,
    SettingRepository,
    LevelRepository,
    VisitRepository,
    CopyRepository,
)
from api.accounts import (
    AccountStatus,
    AccountService,
    status_cache,
)
from api.leveling import calculate_level
from lib.enums import Setting

from .types import PlayerProfile

if TYPE_CHECKING:
    from database.types import AsyncSession
    from lib.types import PlayerID


__all__ = (
    "ProfileService",
)


class ProfileService:
    """
    Reads one player's standing and returns it as a single value.

    `load` records the viewer as a visitor before reading the figures,
    so the count it returns already includes them; it is the only write
    here. XP is read only for the level it resolves to and never
    reaches `PlayerProfile`.

    A visitor sees what the owner allows. `PUBLIC_PROFILE` off answers
    them with an unavailable profile, and `PUBLIC_VIEWS` off leaves
    their visit unrecorded. Neither setting reaches the owner's own
    view of their profile.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._accounts = AccountService(session, cache=status_cache())

        self._players  = PlayerRepository(session)
        self._levels   = LevelRepository(session)
        self._balances = BalanceRepository(session)
        self._copies   = CopyRepository(session)
        self._history  = DrawHistoryRepository(session)
        self._visits   = VisitRepository(session)
        self._settings = SettingRepository(session)

    # ── Reads ─────────────────────────────────────────────────────────────────

    async def load(
        self,
        player_id:  PlayerID,
        /,
        *,
        visited_by: PlayerID | None = None,
    ) -> PlayerProfile:
        """
        Gather one Discord ID's standing, counting the viewer as a
        visitor.

        Parameters
        ----------
        visited_by : `PlayerID` | `None`
            Who is looking. Recorded as a visit on today's UTC date,
            unless it is the owner themselves, `None`, or the owner
            has `PUBLIC_VIEWS` off.

        Returns
        -------
        `PlayerProfile`
            The assembled profile, never `None`. An ID with no profile
            to show carries its status and zeroes, with `is_available`
            False. A profile its owner has closed to visitors answers
            a visitor the same way.
        """
        status = await self._accounts.get_status(player_id)

        if status is not AccountStatus.ACTIVE:
            return PlayerProfile(
                player_id = int(player_id),
                status    = status,
            )

        today = datetime.now(UTC).date()

        if visited_by is not None and int(visited_by) != int(player_id):
            # A closed profile is answered before anything else is
            # read, so a visitor the owner has shut out costs one
            # query rather than eight.
            if not await self._enabled(player_id, Setting.PUBLIC_PROFILE):
                return PlayerProfile(
                    player_id  = int(player_id),
                    status     = status,
                    is_private = True,
                )

            if await self._enabled(player_id, Setting.PUBLIC_VIEWS):
                await self._visits.record_visit(player_id, visited_by, on=today)

        player = await self._players.get(player_id)
        total  = await self._levels.get_xp(player_id)
        last   = await self._history.get_last_draw(player_id)

        return PlayerProfile(
            player_id      = int(player_id),
            status         = status,
            registered_at  = player.created_at if player is not None else None,
            level          = calculate_level(total),
            balances       = await self._balances.get_balances(player_id),
            copies         = await self._copies.count_by_player(player_id),
            distinct_cards = await self._copies.count_distinct_cards(player_id),
            draws          = await self._history.count_by_player(player_id),
            last_draw_at   = last.drawn_at if last is not None else None,
            visitors       = await self._visits.count_visitors_on(
                player_id,
                on = today,
            ),
        )

    # ── Privacy ───────────────────────────────────────────────────────────────

    async def _enabled(
        self,
        player_id: PlayerID,
        setting:   Setting,
        /,
    ) -> bool:
        """Read one of the owner's privacy toggles."""
        return await self._settings.is_enabled(player_id, setting)
