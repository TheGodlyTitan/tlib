from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import (
    timedelta,
    datetime,
    UTC,
)
import calendar
import logging

from database.repositories import (
    SettingRepository,
    BalanceRepository,
    PlayerRepository,
    DailyRepository,
    CopyRepository,
)
from api.accounts import (
    AccountStatus,
    AccountService,
    status_cache,
)
from api.economy import TransactionService
from api.leveling import LevelingService
from zoneinfo import ZoneInfo

from lib.enums import (
    PaymentType,
    CopySource,
)

from .errors import (
    AlreadyClaimedError,
    DailyError,
)
from .rewards import DailyRewardResolver
from .types import (
    GrantedCard,
    ClaimResult,
    DailyBoard,
)

if TYPE_CHECKING:
    from typing import (
        Sequence,
        Mapping,
    )
    from random import Random
    from datetime import date
    from database.models import (
        DailyClaim,
        Player,
    )
    from database.types import AsyncSession
    from lib.types import (
        CurrencyAmounts,
        PlayerID,
    )
    from lib.enums import Unlock
    from api.content import Catalog
    from pools import PoolManager
    from .config import DailiesAPIConfig
    from .rewards import ResolvedReward


__all__ = (
    "DailyService",
)


LOG = logging.getLogger(__name__)


class DailyService:
    """
    Pays a player for turning up, once per day in their own zone, and
    records that they did.

    `load` writes nothing; `claim` writes inside the one session
    `iCollectAPI.get_service` commits or rolls back as a unit, so a
    claim that fails halfway leaves neither a row nor a credit. Both
    resolve the account status first, then the player's
    `ACCOUNT_TIMEZONE`, and measure the claimed day, the streak and
    the month's count from one `datetime.now(zone).date()`.

    A racing double press is refused by the claim row's primary key
    rather than by the read in `claim`, and the loser's transaction
    rolls back whole, so a player is paid exactly once and reads the
    generic failure.

    The draw-side day boundaries are not aligned with this one:
    `DailyDrawBonus` and `DayStreakTrigger` still cut on the UTC day,
    so a player far from UTC can have a claim day and a draw day that
    disagree.
    """

    def __init__(
        self,
        session: AsyncSession,
        *,
        catalog: Catalog,
        pools:   PoolManager,
        config:  DailiesAPIConfig,
        unlocks: Mapping[Unlock, int | None],
        rng:     Random | None = None,
    ) -> None:
        self._catalog = catalog
        self._pools   = pools
        self._rng     = rng

        self._milestones = tuple(sorted(config.milestones))
        self._resolver   = DailyRewardResolver(config, rng=rng)

        self._accounts     = AccountService(session, cache=status_cache())
        self._dailies      = DailyRepository(session)
        self._players      = PlayerRepository(session)
        self._balances     = BalanceRepository(session)
        self._copies       = CopyRepository(session)
        self._settings     = SettingRepository(session)
        self._transactions = TransactionService(session)
        self._leveling     = LevelingService(session, unlocks=unlocks)

    # ── The Board ─────────────────────────────────────────────────────────────

    async def load(self, player_id: PlayerID, /) -> DailyBoard:
        """
        Gather what one player's dailies screen is drawn from.

        Returns
        -------
        `DailyBoard`
            The board, never `None`. An ID with nothing to show gets a
            board claiming nothing and registered today, so a caller
            cannot tell an unregistered ID from a registered one who
            has never claimed.
        """
        status = await self._accounts.get_status(player_id)

        # Before the zone is read, so an ID with no board to draw costs
        # no lookup. Its empty board is dated in UTC, which is the
        # default `DailyBoard.timezone` already carries.
        if status is not AccountStatus.ACTIVE:
            return self._empty(datetime.now(UTC).date())

        zone  = await self._resolve_zone(player_id)
        today = datetime.now(zone).date()

        start, end = self._month_bounds(today)

        player = await self._players.get(player_id)
        claims = await self._dailies.get_claims_between(
            player_id,
            start = start,
            end   = end,
        )
        latest  = await self._dailies.get_latest(player_id)
        total   = await self._dailies.count_for(player_id)
        longest = await self._dailies.get_longest_streak(player_id)

        return self._board(
            today,
            zone    = zone,
            player  = player,
            claims  = claims,
            streak  = self._live_streak(latest, today),
            longest = longest,
            total   = total,
        )

    # ── The Claim ─────────────────────────────────────────────────────────────

    async def claim(self, player_id: PlayerID, /) -> ClaimResult:
        """
        Claim today's daily reward, and pay what it is worth.

        Returns
        -------
        `ClaimResult`
            What was paid, the streak it reached, the milestone it
            landed on if there was one, and the board as it stands
            after.

        Raises
        ------
        `AlreadyClaimedError`
            If the player's latest claim is dated on or after the day
            they are currently on. It is a later date only when they
            have moved their zone west since claiming.
        `DailyError`
            If the account is not ACTIVE.
        """
        status = await self._accounts.get_status(player_id)

        if status is not AccountStatus.ACTIVE:
            raise DailyError(f"Player {player_id} cannot claim: {status}.")

        zone   = await self._resolve_zone(player_id)
        today  = datetime.now(zone).date()
        latest = await self._dailies.get_latest(player_id)

        # `>=` and not `==`: moving zone west moves the player's day
        # backwards, and a claim dated after the day they are on would
        # otherwise insert against a key that does not collide and pay
        # a second time. Moving east is left alone: it gains one claim
        # once, and refusing it would also refuse a player claiming at
        # 09:00 one morning and 08:00 the next.
        if latest is not None and latest.claimed_on >= today:
            raise AlreadyClaimedError(latest.claimed_on)

        streak = self._next_streak(latest, today)
        await self._dailies.record_claim(player_id, on=today, streak=streak)

        start, end = self._month_bounds(today)
        claims     = await self._dailies.get_claims_between(
            player_id,
            start = start,
            end   = end,
        )

        owed = self._resolver.resolve(
            streak       = streak,
            month_claims = len(claims),
        )
        balances, cards = await self._grant(player_id, owed, on=today)

        player = await self._players.get(player_id)
        total  = await self._dailies.count_for(player_id)

        # After the insert, so a claim that just set a new record
        # reports it rather than the one it beat.
        longest = await self._dailies.get_longest_streak(player_id)

        board = self._board(
            today,
            zone    = zone,
            player  = player,
            claims  = claims,
            streak  = streak,
            longest = longest,
            total   = total,
        )

        LOG.info(
            "Player %s claimed the daily for %s (%s): streak=%d month=%d "
            "milestone=%s",
            player_id,
            today.isoformat(),
            zone.key,
            streak,
            len(claims),
            owed.milestone,
        )
        return ClaimResult(
            xp        = owed.xp,
            earnings  = owed.currency,
            balances  = balances,
            streak    = streak,
            board     = board,
            cards     = cards,
            milestone = owed.milestone,
        )

    # ── Granting ──────────────────────────────────────────────────────────────

    async def _grant(
        self,
        player_id: PlayerID,
        owed:      ResolvedReward,
        *,
        on:        date,
    ) -> tuple[CurrencyAmounts, tuple[GrantedCard, ...]]:
        """
        Pay what a claim owes, one branch per reward kind.

        XP goes through `LevelingService`, so a grant that crosses a
        level writes that level's unlocks, and the level-up is not
        announced. Each currency actually credited also writes one
        ledger entry, referencing `on` by its ISO date.

        Returns
        -------
        `tuple[CurrencyAmounts, tuple[GrantedCard, ...]]`
            The balance after each credit, and the copies minted. Both
            empty when the reward paid neither.
        """
        await self._leveling.grant_xp(player_id, owed.xp)

        # `add_balances` skips a non-positive amount, so its keys are
        # exactly the movements that happened.
        balances = await self._balances.add_balances(player_id, owed.currency)

        for currency, balance in balances.items():
            await self._transactions.system_to_player(
                player_id,
                type      = PaymentType.DAILY_REWARD,
                currency  = currency,
                amount    = owed.currency[currency],
                balance   = balance,
                reference = on.isoformat(),
            )

        return balances, await self._issue_cards(player_id, owed)

    async def _issue_cards(
        self,
        player_id: PlayerID,
        owed:      ResolvedReward,
    ) -> tuple[GrantedCard, ...]:
        """
        Roll and issue every card a claim owes.

        A granted card is not a draw: no history row, no pity
        movement, no stat bump and no anti-automation timing, so a
        Pokemon seen only through a daily card does not count towards
        `seen_pokedex`.

        Returns
        -------
        `tuple[GrantedCard, ...]`
            The copies minted, in the order they were rolled. Empty
            when nothing in play paid a card, and short by any print
            the catalog could not resolve.
        """
        cards: list[GrantedCard] = []

        for block in owed.cards:
            pool = self._pools.get_pool(block.pool)

            for _ in range(block.count):
                print_id, _odds = pool.roll(self._rng)
                print_ = self._catalog.print(print_id)

                # A print the pool can roll but the catalog cannot
                # resolve means the pools were built from a newer sync
                # than the catalog. Skipping it costs the player one
                # card rather than the whole claim, which is the cheaper
                # failure: the row is written and the currency credited
                # by the time this runs.
                if print_ is None:
                    LOG.error(
                        "Daily card for %s skipped: print %s not in catalog.",
                        player_id,
                        print_id,
                    )
                    continue

                copy = await self._copies.issue(
                    player_id = player_id,
                    print_id  = print_.id,
                    card_id   = print_.card_id,
                    source    = CopySource.REWARDED,
                )
                cards.append(GrantedCard(copy=copy, print=print_))

        return tuple(cards)

    # ── The Zone ──────────────────────────────────────────────────────────────

    async def _resolve_zone(self, player_id: PlayerID, /) -> ZoneInfo:
        """Read the zone this player's day is measured in."""
        return await self._settings.get_timezone(player_id)

    # ── The Streak ────────────────────────────────────────────────────────────

    def _next_streak(self, latest: DailyClaim | None, today: date) -> int:
        """
        Work out the run length a claim made today reaches.

        Returns
        -------
        `int`
            One more than the latest claim's streak when that claim
            was yesterday's, and 1 otherwise: a missed day resets.
        """
        if latest is None or latest.claimed_on != today - timedelta(days=1):
            return 1

        return latest.streak + 1

    def _live_streak(self, latest: DailyClaim | None, today: date) -> int:
        """
        Work out the run length a player is currently on.

        Returns
        -------
        `int`
            The latest claim's streak when that claim was today's or
            yesterday's, and 0 otherwise, so a missed day reports no
            run rather than one the next claim resets.
        """
        if latest is None or latest.claimed_on < today - timedelta(days=1):
            return 0

        return latest.streak

    # ── The Month ─────────────────────────────────────────────────────────────

    def _month_bounds(self, today: date) -> tuple[date, date]:
        """
        Return the first and last day of a date's calendar month.

        Returns
        -------
        `tuple[date, date]`
            The first and the last day, both inclusive, which is how
            `get_claims_between` reads a span.
        """
        last = calendar.monthrange(today.year, today.month)[1]

        return today.replace(day=1), today.replace(day=last)

    # ── Assembly ──────────────────────────────────────────────────────────────

    def _board(
        self,
        today:   date,
        *,
        zone:    ZoneInfo,
        player:  Player | None,
        claims:  Sequence[DailyClaim],
        streak:  int,
        longest: int,
        total:   int,
    ) -> DailyBoard:
        """
        Assemble a board out of the reads behind it.

        Parameters
        ----------
        today : `date`
            The day every field is measured from.
        zone : `ZoneInfo`
            The zone `today` was read in.
        player : `Player` | `None`
            Their row, read for its registration date. `None` falls
            back to `today`.
        claims : `Sequence[DailyClaim]`
            Their claims inside `today`'s calendar month, which the
            month count is taken from.
        """
        registered = player.registered_at.date() if player else today

        return DailyBoard(
            today          = today,
            registered_on  = registered,
            timezone       = zone,
            claimed_days   = frozenset(claim.claimed_on for claim in claims),
            streak         = streak,
            longest_streak = longest,
            total          = total,
            month_claims   = len(claims),
            milestones     = self._milestones,
        )

    def _empty(self, today: date) -> DailyBoard:
        """
        Build the board a non-ACTIVE account is answered with.

        Returns
        -------
        `DailyBoard`
            A board claiming nothing, registered on `today`, carrying
            the configured milestone thresholds.
        """
        return DailyBoard(
            today         = today,
            registered_on = today,
            milestones    = self._milestones,
        )
