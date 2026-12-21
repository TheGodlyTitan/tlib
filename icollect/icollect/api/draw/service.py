from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import asdict
from datetime import (
    datetime,
    UTC,
)
import logging

from sqlalchemy import event

from database.repositories import (
    DrawHistoryRepository,
    SettingRepository,
    BalanceRepository,
    PityRepository,
    CopyRepository,
    StatRepository,
)
from api.leveling import LevelingService
from api.economy import TransactionService
from lib.enums import (
    AchievementStat,
    NotifyTarget,
    PaymentType,
    CopySource,
    Currency,
)

from .errors import CopyNotDiscardable
from .rewards import RewardResolver
from .rolling import DrawRoller
from .buffer import draw_buffer
from .types import (
    DiscardOutcome,
    RewardOutcome,
    BonusContext,
    DrawResult,
    DrawEntry,
)

if TYPE_CHECKING:
    from typing import Mapping
    from random import Random
    from lib.enums import (
        CardRarity,
        Unlock,
    )
    from lib.types import (
        PlayerID,
        PrintID,
        CardID,
        CopyID,
    )
    from database.types import AsyncSession
    from api.content import Catalog
    from pools import PoolManager
    from api.leveling import XPGrant
    from .rules import (
        DiscardConfig,
        RewardsConfig,
        RecencyConfig,
        PityConfig,
    )
    from .buffer import DrawBuffer
    from .types import RollOutcome


__all__ = (
    "DrawService",
)


LOG = logging.getLogger(__name__)


class DrawService:
    """
    Commits a draw: rolls a print, issues the copy, and pays the player.

    Orchestration only; selection belongs to `DrawRoller` and reward
    maths to `RewardResolver`. The ordering is load-bearing: the copy is
    issued and the log entry buffered before the counts are read, so both
    include this draw, and the payout is resolved last because it keys on
    those counts.

    Every write lands on the one session `iCollectAPI.get_service` commits
    on clean exit, payment rows included. The log entry is the exception:
    `DrawBuffer` takes it immediately, because this same draw's recency
    windows and counts read it straight back, and a rollback takes it out
    again. An entry a flush has already written cannot be taken back, so
    a flush landing while a draw is open can leave a log row behind for a
    draw that then failed.
    """

    def __init__(
        self,
        session:         AsyncSession,
        *,
        catalog:         Catalog,
        pools:           PoolManager,
        pool_id:         str,
        discard_payouts: DiscardConfig,
        pity_rules:      PityConfig,
        recency:         RecencyConfig,
        rewards:         RewardsConfig,
        unlocks:         Mapping[Unlock, int | None],
        buffer:          DrawBuffer | None = None,
        rng:             Random | None = None,
    ) -> None:
        self._catalog         = catalog
        self._pools           = pools
        self._pool_id         = pool_id
        self._discard_payouts = discard_payouts
        self._pity_rules      = pity_rules
        self._buffer          = buffer if buffer is not None else draw_buffer()

        self._buffered: list[DrawEntry] = []

        self._copies   = CopyRepository(session)
        self._history  = DrawHistoryRepository(session)
        self._balances = BalanceRepository(session)
        self._pity     = PityRepository(session)
        self._stats    = StatRepository(session)
        self._settings = SettingRepository(session)

        self._transactions = TransactionService(session)

        self._leveling = LevelingService(session, unlocks=unlocks)

        self._roller = DrawRoller(
            catalog    = catalog,
            pools      = pools,
            history    = self._history,
            buffer     = self._buffer,
            pity       = self._pity,
            pool_id    = pool_id,
            pity_rules = pity_rules,
            recency    = recency,
            rng        = rng,
        )
        self._rewards = RewardResolver(rewards, rng=rng)

        sync = session.sync_session
        event.listen(sync, "after_commit", self._release)
        event.listen(sync, "after_soft_rollback", self._discard)

    # ── Draws ─────────────────────────────────────────────────────────────────

    async def draw(self, player_id: PlayerID, /) -> DrawResult:
        """
        Roll a card for a player and commit it.

        Returns
        -------
        `DrawResult`
            The copy created, what was rolled, and what it paid.

        Raises
        ------
        `DrawPoolUnavailable`
            If there is nothing drawable to give them.
        `DrawPoolInconsistencyError`
            If the pool and catalog have gone out of sync.
        """
        roll = await self._roller.roll(player_id)
        return await self._commit(player_id, roll)

    async def draw_specific(
        self,
        player_id: PlayerID,
        print_id:  PrintID,
    ) -> DrawResult:
        """
        Grant a specific print as though it had been drawn.

        Bypasses pool selection, pity and recency, but commits
        identically: the copy, the log entry and the rewards are real.

        Returns
        -------
        `DrawResult`
            The committed draw.

        Raises
        ------
        `DrawPoolInconsistencyError`
            If `print_id` is absent from the catalog.
        """
        roll = await self._roller.roll_specific(print_id)
        LOG.debug(
            "Granting print %r to player %s outside the normal roll.",
            print_id,
            player_id,
        )
        return await self._commit(player_id, roll)

    # ── Discards ──────────────────────────────────────────────────────────────

    async def discard(
        self,
        player_id: PlayerID,
        copy_id:   CopyID,
    ) -> DiscardOutcome:
        """
        Throw a copy away and pay the player for having drawn it.

        The copy is soft deleted, so the draw that produced it stays in
        the log and `total_drawn` still counts it. The rarity paid for is
        read off the copy's own card, never taken from the caller.

        Returns
        -------
        `DiscardOutcome`
            The coins paid and the balance they left. Zero coins for a
            rarity the discard table does not list, and the copy is
            gone either way.

        Raises
        ------
        `CopyNotDiscardable`
            If the copy is already gone, or belongs to someone else.
        """
        copy = await self._copies.get(copy_id, load=("card",))

        if copy is None or copy.player_id != player_id:
            raise CopyNotDiscardable(copy_id)

        rarity = copy.card.rarity
        coins  = self._discard_payouts.resolve(rarity)

        await self._copies.soft_delete(copy_id)

        # Credited even at zero, which is a no-op that still reports
        # the balance the embed shows. The payment row is not written
        # for it: `payment_history` refuses a zero amount outright.
        balance = await self._balances.add_balance(
            player_id,
            Currency.COIN,
            coins,
        )

        if coins > 0:
            await self._transactions.system_to_player(
                player_id,
                type      = PaymentType.CARD_DISCARD,
                currency  = Currency.COIN,
                amount    = coins,
                balance   = balance,
                reference = str(copy_id),
            )

        LOG.debug(
            "Player %s discarded copy %s (%s) for %d coin.",
            player_id,
            copy_id,
            rarity,
            coins,
        )

        return DiscardOutcome(coins=coins, balance=balance)

    # ── Commit ────────────────────────────────────────────────────────────────

    async def _commit(
        self,
        player_id: PlayerID,
        roll:      RollOutcome,
    ) -> DrawResult:
        """
        Turn a roll into an owned copy, a log entry, and a payout.
        """
        print_ = roll.print
        card   = roll.card

        copy = await self._copies.issue(
            player_id = player_id,
            print_id  = print_.id,
            card_id   = card.id,
            source    = CopySource.DRAWN,
        )

        entry = self._buffer_draw(player_id, roll, copy.id)

        owned_count = await self._copies.count_by_card(card.id, player_id=player_id)
        total_drawn = await self._drawn_count(player_id, card.id)

        owned_prints = await self._copies.count_by_print(
            print_.id,
            player_id = player_id,
        )

        await self._update_pity(player_id, card.rarity, was_pity=roll.was_pity)
        await self._bump_stats(
            player_id,
            card.rarity,
            duplicate = owned_prints > 1,
        )

        reward = await self._pay(
            player_id,
            roll,
            await self._bonus_context(player_id, owned_count, entry=entry),
        )

        LOG.debug(
            "Player %s drew %s (%s) odds=%.8f pool=%r pity=%s attempts=%d",
            player_id,
            card.name,
            print_.id,
            roll.odds,
            roll.pool_id,
            roll.was_pity,
            roll.attempts,
        )

        return DrawResult(
            copy         = copy,
            roll         = roll,
            reward       = reward,
            owned_count  = owned_count,
            total_drawn  = total_drawn,
            owned_prints = owned_prints,
            drawn_at     = entry.drawn_at,
        )

    # ── Buffering ─────────────────────────────────────────────────────────────

    def _buffer_draw(
        self,
        player_id: PlayerID,
        roll:      RollOutcome,
        copy_id:   CopyID,
    ) -> DrawEntry:
        """
        Buffer the log entry for the draw being committed.

        Taken by the buffer immediately rather than on commit, because
        this same draw's counts and recency windows read it back.
        `_discard` takes it out again if the transaction does not survive.
        """
        print_ = roll.print
        card   = roll.card

        entry = DrawEntry(
            player_id = player_id,
            print_id  = print_.id,
            card_id   = card.id,
            copy_id   = copy_id,
            pool_id   = roll.pool_id,
            odds      = roll.odds,
            was_pity  = roll.was_pity,
            drawn_at  = datetime.now(UTC),
        )

        self._buffer.add(entry)
        self._buffered.append(entry)
        return entry

    def _release(self, _session) -> None:
        """
        Let go of the entries this service buffered, on commit.

        What they describe has landed, so a later rollback on the same
        session must not take them back out of the buffer.
        """
        self._buffered.clear()

    def _discard(self, _session, _transaction=None) -> None:
        """
        Take this service's entries out of the buffer, on rollback.

        Hooked to `after_soft_rollback` rather than `after_rollback`,
        which fires only where a DBAPI transaction had begun: a draw
        refused before any SQL would otherwise keep its entry.
        """
        if not self._buffered:
            return

        LOG.debug(
            "Dropped %d buffered draw entries on rollback.",
            len(self._buffered),
        )
        self._buffer.discard(self._buffered)
        self._buffered.clear()

    # ── Counts ────────────────────────────────────────────────────────────────
    #
    # Both read what is buffered and what is written, because a draw is
    # logged to memory now and to `draw_history` up to a flush interval
    # later. A count that read only the table would fall behind by every
    # draw in the current interval, which is the lifetime count the
    # `draw_count` bonus fires on and the per-card count the embed shows.

    async def _draw_count(self, player_id: PlayerID, /) -> int:
        """
        Return how many times a player has ever drawn.

        Returns
        -------
        `int`
            The count, including the draw currently being committed.
        """
        written  = await self._history.count_by_player(player_id)
        buffered = self._buffer.entries(player_id=player_id)
        return written + len(buffered)

    async def _drawn_count(
        self,
        player_id: PlayerID,
        card_id:   CardID,
    ) -> int:
        """
        Return how many times a player has drawn a given card.

        Returns
        -------
        `int`
            The count, including the draw currently being committed.
        """
        written = await self._history.count_by_card_for_player(
            player_id = player_id,
            card_id   = card_id,
        )

        buffered = self._buffer.entries(player_id=player_id)
        return written + sum(
            1 for entry in buffered if entry.card_id == card_id
        )

    # ── Rewards ───────────────────────────────────────────────────────────────

    async def _bonus_context(
        self,
        player_id:   PlayerID,
        owned_count: int,
        *,
        entry:       DrawEntry,
    ) -> BonusContext:
        """
        Gather the player facts the bonus triggers read.

        Parameters
        ----------
        entry : `DrawEntry`
            The entry this draw just buffered, excluded from the
            first-of-day check; counting it would make no draw the first.
        """
        return BonusContext(
            owned_count    = owned_count,
            total_draws    = await self._draw_count(player_id),
            is_first_today = await self._is_first_today(player_id, entry),
        )

    async def _is_first_today(
        self,
        player_id: PlayerID,
        entry:     DrawEntry,
    ) -> bool:
        """
        Whether this draw is the player's first of their own day.

        Read from the log, buffered entries ahead of written ones, with
        `entry` skipped by identity — it is already buffered, so a naive
        check would find it and the bonus would never fire. The day is
        the one the player's `ACCOUNT_TIMEZONE` is on, the same day
        `DailyService` cuts a claim on.

        Returns
        -------
        `bool`
            `True` if no earlier draw on the player's current day.
        """
        buffered = [
            pending
            for pending in self._buffer.entries(player_id=player_id)
            if pending is not entry
        ]

        if buffered:
            previous = buffered[-1]
        else:
            previous = await self._history.get_last_draw(player_id)

        if previous is None:
            return True

        zone = await self._settings.get_timezone(player_id)
        last = previous.drawn_at.astimezone(zone).date()

        return last != datetime.now(zone).date()

    async def _pay(
        self,
        player_id: PlayerID,
        roll:      RollOutcome,
        context:   BonusContext,
    ) -> RewardOutcome:
        """
        Resolve the payout and credit it.

        Returns
        -------
        `RewardOutcome`
            The payout, with `new_balances` filled in from the credit,
            `level_up` set when the XP crossed a threshold the player
            wants to hear about, and `level_up_target` naming where
            they want to hear about it.
        """
        owed = self._rewards.resolve(roll.print, context)

        if owed.is_empty:
            return owed

        level_up: XPGrant | None = None
        target                   = NotifyTarget.OFF

        if owed.xp:
            # Through `LevelingService` rather than `LevelRepository`, so
            # the grant can notice it crossed a level: the repository
            # only knows the new total, and `mark_level_up` and the
            # unlocks the new level carries both need the comparison.
            grant = await self._leveling.grant_xp(player_id, owed.xp)

            if grant.levelled_up:
                # One extra read, on the rare draw that levelled
                # somebody. A player who switched the message off
                # still levels up; the outcome is simply dropped.
                # Where the other two targets put it is the cog's
                # decision, so the target rides along rather than
                # being read a second time up there.
                target   = await self._leveling.level_up_target(player_id)
                level_up = grant if target is not NotifyTarget.OFF else None

        balances = await self._balances.add_balances(player_id, owed.earnings)
        print_id = roll.print.id

        # One entry per currency actually credited. `add_balances`
        # skips a non-positive amount, so its keys are exactly the
        # movements that happened and `earnings` supplies each figure.
        # Buffered rather than written: a draw is the most frequent
        # movement in the game, and `TransactionFlushJob` writes a
        # whole interval of them in one statement.
        for currency, balance in balances.items():
            await self._transactions.system_to_player(
                player_id,
                type      = PaymentType.DRAW_REWARD,
                currency  = currency,
                amount    = owed.earnings[currency],
                balance   = balance,
                reference = print_id,
            )

        if owed.bonuses:
            LOG.debug(
                "Player %s earned bonus(es) %s on draw of %s.",
                player_id,
                ", ".join(owed.bonuses),
                print_id,
            )

        return RewardOutcome(
            xp              = owed.xp,
            earnings        = owed.earnings,
            new_balances    = balances,
            bonuses         = owed.bonuses,
            level_up        = level_up,
            level_up_target = target,
        )

    # ── Pity ──────────────────────────────────────────────────────────────────

    async def _update_pity(
        self,
        player_id: PlayerID,
        rarity:    CardRarity,
        *,
        was_pity:  bool,
    ) -> None:
        """
        Advance or reset the player's pity streak.

        A pity-triggered draw always resets, whatever it produced.
        Otherwise the streak advances only for a rarity in `counters`,
        and any other rarity resets it. Does nothing while pity is off.
        """
        pity = self._pity_rules
        if not pity.enabled:
            return

        if was_pity or rarity not in pity.counters:
            await self._pity.reset_pity(player_id)
            return

        await self._pity.increment_pity(player_id)

    # ── Counters ──────────────────────────────────────────────────────────────

    async def _bump_stats(
        self,
        player_id: PlayerID,
        rarity:    CardRarity,
        *,
        duplicate: bool,
    ) -> None:
        """
        Count this draw toward the player's achievement counters.

        `DRAWS_TOTAL` always, plus the rarity's bucket, the duplicate
        counter when the print was already held, and the rare streak.
        The streak is the one counter that goes down: a draw under rare
        sets it back to zero.

        Parameters
        ----------
        duplicate : `bool`
            Whether the player already owned a copy of the print drawn.
        """
        counters = {AchievementStat.DRAWS_TOTAL: 1}

        bucket = AchievementStat.for_rarity(rarity)
        if bucket is not None:
            counters[bucket] = 1

        if duplicate:
            counters[AchievementStat.DRAWS_DUPLICATE] = 1

        streak = AchievementStat.streak_for_rarity(rarity)
        if streak is not None:
            counters[streak] = 1

        await self._stats.add_stats(player_id, counters)

        if streak is None:
            await self._stats.set_stats(
                player_id,
                {AchievementStat.DRAWS_RARE_STREAK: 0},
            )

    # ── Inspection ────────────────────────────────────────────────────────────

    async def preview_pool(self, player_id: PlayerID, /) -> RollOutcome:
        """
        Roll without committing anything.

        Shows what a draw would produce for this player, their pity
        streak included. No copy is issued, so no `DrawResult` exists.
        """
        return await self._roller.roll(player_id)

    def pool_is_drawable(self, pool_id: str | None = None) -> bool:
        """
        Whether a pool currently holds anything rollable.

        Parameters
        ----------
        pool_id : `str` | `None`
            The pool to check. `None` checks the configured standard pool.

        Returns
        -------
        `bool`
            `False` for an unknown pool as well as an empty one.
        """
        target = pool_id if pool_id is not None else self._pool_id
        if target not in self._pools:
            return False
        return not self._pools.get_pool(target).is_empty

    # ── Flushing ──────────────────────────────────────────────────────────────

    async def flush(self) -> int:
        """
        Write every buffered draw entry in one batch.

        The only path out of the buffer, called by `DrawFlushJob` on its
        interval. A failed write hands its entries back before raising,
        so the next flush retries them in the order the draws happened.

        Returns
        -------
        `int`
            How many entries were written. Zero when the buffer was
            empty, which costs no query.
        """
        entries = self._buffer.drain()

        if not entries:
            return 0

        try:
            written = await self._history.record_many(
                [asdict(entry) for entry in entries],
            )
        except Exception:
            self._buffer.restore(entries)
            raise

        LOG.debug("Wrote %d buffered draw entries.", written)
        return written
