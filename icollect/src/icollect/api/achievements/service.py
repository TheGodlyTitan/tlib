from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import timedelta
import logging

from database.repositories import (
    AchievementRepository,
    DrawHistoryRepository,
    BalanceRepository,
    SettingRepository,
    PlayerRepository,
    StatRepository,
)
from api.economy import TransactionService
from api.leveling import LevelingService
from zoneinfo import ZoneInfo

from lib.enums import (
    PaymentType,
)

from .triggers import (
    AccountAnniversaryTrigger,
    RepeatedDrawTrigger,
    SeenPokedexTrigger,
    TimeWindowTrigger,
    DayStreakTrigger,
    CountStatTrigger,
)
from .types import (
    AchievementProgress,
    AchievementEntry,
    AchievementBoard,
)

if TYPE_CHECKING:
    from typing import (
        Collection,
        Sequence,
        Mapping,
    )
    from datetime import (
        datetime,
        date,
    )
    from lib.enums import (
        AchievementStat,
        Unlock,
    )
    from lib.types import (
        PlayerID,
        CardID,
    )
    from database.types import AsyncSession
    from .config import AchievementDefinition
    from .index import AchievementIndex
    from .types import AchievementEvent


__all__ = (
    "AchievementService",
)


LOG = logging.getLogger(__name__)


class AchievementService:
    """
    Decides what a player has just earned, and records it.

    Orchestration only. Which definitions an event could have
    advanced belongs to `AchievementIndex`, whether a player satisfies
    one belongs to the trigger model that states its fields, and the
    rows belong to `AchievementRepository`. What is left here is the
    order those happen in: read what they hold, narrow to candidates,
    read the progress those candidates name, evaluate in memory,
    record in one insert.

    Nothing here is on the path of the action that raised the event.
    The counters were written in that action's own transaction, so a
    process that dies between the two loses only time: the next action
    raises an event with the same candidates and earns the same thing.

    `evaluate` returns what was earned and tells nobody; announcing is
    the caller's business, and a caller wanting to name the reward
    reads it off the definitions that came back. The row and the
    credit land in this transaction together or not at all, which is
    what stops a reward being paid twice.

    `enabled` is bound by the provider off the live config, so a
    caller does not read another feature's section to find out
    whether to ask. Off, nothing is read, earned or paid.
    """

    def __init__(
        self,
        session: AsyncSession,
        *,
        index:   AchievementIndex,
        unlocks: Mapping[Unlock, int | None],
        enabled: bool = True,
    ) -> None:
        self._index   = index
        self._enabled = enabled

        self._achievements = AchievementRepository(session)
        self._stats        = StatRepository(session)
        self._history      = DrawHistoryRepository(session)
        self._balances     = BalanceRepository(session)
        self._players      = PlayerRepository(session)
        self._settings     = SettingRepository(session)

        self._transactions = TransactionService(session)
        self._leveling     = LevelingService(session, unlocks=unlocks)

    # ── Evaluation ────────────────────────────────────────────────────────────

    async def evaluate(
        self,
        player_id: PlayerID,
        event:     AchievementEvent,
    ) -> list[AchievementDefinition]:
        """
        Record everything this event newly earned a player.

        Granting is `DO NOTHING` on conflict, so a caller that
        evaluated the same event twice writes the row once and is told
        twice what it found.

        Parameters
        ----------
        player_id : `PlayerID`
            The player who acted. Must be registered: the foreign key
            on the row rejects an ID with no account.
        event : `AchievementEvent`
            What the action moved.

        Returns
        -------
        `list[AchievementDefinition]`
            What was earned, in file order. Empty is the usual answer,
            and always the answer while the feature is switched off.
        """
        if not self._enabled:
            return []

        earned     = await self._achievements.get_earned(player_id)
        candidates = self._index.candidates(event, earned=earned)

        if not candidates:
            return []

        progress = await self._read_progress(
            player_id,
            event,
            candidates,
            earned = earned,
        )
        newly    = [
            definition
            for definition in candidates
            if definition.trigger.evaluate(progress)
        ]

        if not newly:
            return []

        await self._achievements.grant(
            player_id,
            [definition.id for definition in newly],
        )
        await self._pay(player_id, newly)

        LOG.info(
            "Player %s earned achievement(s) %s.",
            player_id,
            ", ".join(definition.id for definition in newly),
        )
        return newly

    # ── The Page ──────────────────────────────────────────────────────────────

    async def load(self, player_id: PlayerID, /) -> AchievementBoard:
        """
        Read everything a player may see of their achievements.

        One read of their rows, then the definitions arranged against
        it. The counters are not read, so a board says what is earned
        and not how far off the rest is, and nothing is evaluated:
        opening the page cannot earn anything.

        Parameters
        ----------
        player_id : `PlayerID`
            The player to read. Any player: a profile reads the same
            board for `earned` and `total`.

        Returns
        -------
        `AchievementBoard`
            Their entries and their standing. Empty while the feature
            is switched off, because an empty board is what a page
            that refuses shows.
        """
        if not self._enabled:
            return AchievementBoard()

        rows = await self._achievements.get_achievements(player_id)
        when = {row.achievement_id: row.earned_at for row in rows}

        entries = tuple(
            AchievementEntry(definition, when.get(definition.id))
            for definition in self._index.definitions
            if not definition.hidden or definition.id in when
        )

        visible = [
            entry for entry in entries if not entry.definition.hidden
        ]

        return AchievementBoard(
            entries = entries,
            earned  = sum(1 for entry in visible if entry.is_earned),
            total   = len(visible),
        )

    # ── Rewards ───────────────────────────────────────────────────────────────

    async def _pay(
        self,
        player_id: PlayerID,
        earned:    Sequence[AchievementDefinition],
    ) -> None:
        """
        Pay what each of these achievements is worth.

        One achievement at a time rather than one summed credit, so
        each ledger entry's `reference` names the achievement that
        paid it. XP goes through `LevelingService`, so a grant that
        crosses a level writes the unlocks that level carries; the
        crossing is not announced.

        Parameters
        ----------
        player_id : `PlayerID`
            The player to pay.
        earned : `Sequence[AchievementDefinition]`
            What they just earned. A definition with no reward block
            pays nothing and is skipped.
        """
        for definition in earned:
            reward = definition.reward

            if reward is None:
                continue

            if reward.xp:
                await self._leveling.grant_xp(player_id, reward.xp)

            # One entry per currency actually credited. `add_balances`
            # skips a non-positive amount, so its keys are exactly the
            # movements that happened. Buffered by
            # `TransactionService` until this transaction commits, so
            # an evaluation that rolls back records no payment either.
            balances = await self._balances.add_balances(
                player_id,
                reward.currency,
            )

            for currency, balance in balances.items():
                await self._transactions.system_to_player(
                    player_id,
                    type      = PaymentType.ACHIEVEMENT_REWARD,
                    currency  = currency,
                    amount    = reward.currency[currency],
                    balance   = balance,
                    reference = definition.id,
                )

    # ── Progress ──────────────────────────────────────────────────────────────

    async def _read_progress(
        self,
        player_id:  PlayerID,
        event:      AchievementEvent,
        candidates: Sequence[AchievementDefinition],
        *,
        earned:     Collection[str],
    ) -> AchievementProgress:
        """
        Read everything the candidates will be judged on.

        Scoped to what they ask for rather than to the player: a
        counter no candidate reads is not read, the Pokédex read
        covers the numbers the candidates name rather than all 1,025,
        and the timezone, registration, streak and repeat reads happen
        only when a candidate wants them. What the player holds is
        passed in rather than read again, since the candidates were
        narrowed by it.

        The event's own day is added to `active_days`: the draw being
        judged is still in `DrawBuffer`, so written history would have
        no streak reaching today. While the draw is the only producer,
        an event on a day is a draw on that day.

        Parameters
        ----------
        player_id : `PlayerID`
            The player being judged.
        event : `AchievementEvent`
            What they just did, which the triggers judging the action
            read off the progress.
        candidates : `Sequence[AchievementDefinition]`
            What is about to be evaluated, and what every read below
            is scoped to.
        earned : `Collection[str]`
            The ids they held before this evaluation.

        Returns
        -------
        `AchievementProgress`
            Their standing, as the triggers read it.
        """
        stats:   set[AchievementStat] = set()
        numbers: set[int]             = set()

        anniversary = False
        clock       = False
        days        = 0
        window      = 0

        for definition in candidates:
            match definition.trigger:
                case CountStatTrigger() as trigger:
                    stats.add(trigger.stat)
                case SeenPokedexTrigger() as trigger:
                    numbers |= trigger.numbers
                case AccountAnniversaryTrigger():
                    anniversary = True
                    clock       = True
                case TimeWindowTrigger():
                    clock = True
                case DayStreakTrigger() as trigger:
                    days = max(days, trigger.target)
                case RepeatedDrawTrigger() as trigger:
                    window = max(window, trigger.window)

        zone = ZoneInfo("Etc/UTC")

        if days or clock:
            zone = await self._settings.get_timezone(player_id)

        registered: datetime | None = None

        if anniversary:
            player     = await self._players.get(player_id)
            registered = player.registered_at if player is not None else None

        active: frozenset[date] = frozenset()

        if days:
            # One day wider than the run, so the earliest local day in
            # it cannot start before the window does.
            since = event.at - timedelta(days=days)
            drawn = await self._history.get_draw_days(
                player_id,
                since = since,
                zone  = zone,
            )
            today  = event.at.astimezone(zone).date()
            active = frozenset(drawn | {today})

        recent: tuple[CardID, ...] = ()

        if window:
            entries = await self._history.get_history(
                player_id = player_id,
                limit     = window,
            )
            recent = tuple(entry.card_id for entry in entries)

        return AchievementProgress(
            stats = await self._stats.get_stats(player_id, stats),
            seen  = frozenset(
                await self._history.get_seen_pokedex(
                    player_id,
                    numbers = numbers,
                ),
            ),
            event         = event,
            earned        = frozenset(earned),
            registered_at = registered,
            active_days   = active,
            recent_cards  = recent,
            timezone      = zone,
        )
