from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass
import logging

if TYPE_CHECKING:
    from random import Random
    from lib.types import CurrencyAmounts
    from .config import (
        DailiesAPIConfig,
        DailyReward,
        CardReward,
    )


__all__ = (
    "DailyRewardResolver",
    "ResolvedReward",
)


LOG = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ResolvedReward:
    """
    What a claim owes, before anything has been written.

    Says what is owed rather than what was paid: the balances and the
    minted copies are facts only the session knows.

    Attributes
    ----------
    xp : `int`
        Experience owed, summed across every reward in play.
    currency : `CurrencyAmounts`
        Amount owed per currency, summed the same way. A currency that
        rolled nothing is absent.
    cards : `tuple[CardReward, ...]`
        The card blocks to roll, one per reward in play that names
        one. Rolling them needs the pools the resolver cannot see.
    milestone : `int` | `None`
        The milestone threshold the month's count landed on exactly,
        or `None` when it landed between two of them.
    """

    xp:        int
    currency:  CurrencyAmounts
    cards:     tuple[CardReward, ...] = ()
    milestone: int | None             = None


class DailyRewardResolver:
    """
    Works out what a claim pays, without writing anything.

    Pure but for `rng`: given the config, the streak and the month's
    claim count it returns a `ResolvedReward` and touches no session,
    and seeding `rng` drives a payout to an exact figure.

    A claim pays the base reward, the streak tier the run has reached
    and the milestone it landed on, stacked by addition: XP sums,
    currency sums per currency, and each card block is rolled on its
    own. A streak tier pays on every claim at or above its threshold,
    while a milestone pays once, on the claim whose month count hits
    the threshold exactly.
    """

    def __init__(
        self,
        config: DailiesAPIConfig,
        *,
        rng:    Random | None = None,
    ) -> None:
        self._config = config
        self._rng    = rng

    # ── Resolution ────────────────────────────────────────────────────────────

    def resolve(
        self,
        *,
        streak:       int,
        month_claims: int,
    ) -> ResolvedReward:
        """
        Work out the full payout for one claim.

        Parameters
        ----------
        streak : `int`
            The run length this claim reaches, including it.
        month_claims : `int`
            The player's claims inside the current calendar month,
            including this one. A milestone fires on an exact match.

        Returns
        -------
        `ResolvedReward`
            XP and currency owed, the card blocks to roll, and the
            milestone that fired. A claim with no tier and no
            milestone still pays the base reward.
        """
        config    = self._config
        milestone = month_claims if month_claims in config.milestones else None

        rewards = [config.reward]

        tier = self._tier(streak)
        if tier is not None:
            rewards.append(tier)

        if milestone is not None:
            rewards.append(config.milestones[milestone])

        xp       = 0
        currency = {}
        cards    = []

        for reward in rewards:
            xp += int(reward.xp.roll(self._rng))

            for unit, amount in reward.currency.items():
                rolled = int(amount.roll(self._rng))
                if rolled > 0:
                    currency[unit] = currency.get(unit, 0) + rolled

            if reward.cards is not None:
                cards.append(reward.cards)

        resolved = ResolvedReward(
            xp        = xp,
            currency  = currency,
            cards     = tuple(cards),
            milestone = milestone,
        )

        LOG.debug(
            "Resolved daily: streak=%d month=%d xp=%d currency=%r "
            "cards=%d milestone=%s",
            streak,
            month_claims,
            resolved.xp,
            resolved.currency,
            len(resolved.cards),
            resolved.milestone,
        )
        return resolved

    # ── The Streak Ladder ─────────────────────────────────────────────────────

    def _tier(self, streak: int) -> DailyReward | None:
        """
        Pick the streak tier a run length has earned.

        Returns
        -------
        `DailyReward` | `None`
            The highest configured tier at or below `streak`, or
            `None` for a run shorter than every threshold.
        """
        reached = [
            count for count in self._config.streaks if count <= streak
        ]
        if not reached:
            return None

        return self._config.streaks[max(reached)]
