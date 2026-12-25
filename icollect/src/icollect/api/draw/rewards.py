from __future__ import annotations
from typing import TYPE_CHECKING
import logging
import random

from .types import RewardOutcome

if TYPE_CHECKING:
    from random import Random
    from lib.types import CurrencyAmounts
    from api.content import Print
    from .rules import (
        RewardsConfig,
        RewardEntry,
    )
    from .types import BonusContext


__all__ = (
    "RewardResolver",
)


LOG = logging.getLogger(__name__)


class RewardResolver:
    """
    Works out what a draw pays, without writing anything.

    Pure but for randomness, which is injectable: every `Range` is rolled
    through `rng`, so seeding it makes a payout reproducible.

    A payout stacks the rarity entry, the variant multiplier, the flat
    variant reward, then the bonuses, in that order. The multiplier
    applies to the rarity entry alone — never to the flat variant reward
    or to a bonus. `new_balances` is left to whoever performs the credit.
    """

    # The order bonuses are evaluated and reported in. Fixed rather than
    # read off the config model's field order, so adding a field cannot
    # silently reorder an existing payout's `bonuses` tuple.
    BONUS_ORDER = ("new_card", "daily_draw", "draw_count", "lucky_draw")

    def __init__(
        self,
        config: RewardsConfig,
        *,
        rng:    Random | None = None,
    ) -> None:
        self._config = config
        self._rng    = rng

    # ── Resolution ────────────────────────────────────────────────────────────

    def resolve(
        self,
        print_:  Print,
        context: BonusContext,
    ) -> RewardOutcome:
        """
        Work out the full payout for one draw.

        Returns
        -------
        `RewardOutcome`
            XP, currency owed, and which bonuses fired. `new_balances` is
            empty — the caller credits and fills it in.
        """
        xp, earnings = self._base(print_)
        bonuses      = self._apply_bonuses(context, earnings)

        for _, bonus_xp in bonuses:
            xp += bonus_xp

        outcome = RewardOutcome(
            xp       = xp,
            earnings = earnings,
            bonuses  = tuple(name for name, _ in bonuses),
        )

        LOG.debug(
            "Resolved reward for %s: xp=%d earnings=%r bonuses=%r",
            print_.id,
            outcome.xp,
            outcome.earnings,
            outcome.bonuses,
        )
        return outcome

    # ── Base Reward ───────────────────────────────────────────────────────────

    def _base(self, print_: Print) -> tuple[int, CurrencyAmounts]:
        """
        Resolve the rarity reward, scaled by variant and topped up by the
        flat variant bonus.

        Returns
        -------
        `tuple[int, CurrencyAmounts]`
            Base XP and currency. Zero and empty for a rarity with no
            entry, except for a flat variant reward, which is granted
            for the variant rather than for the rarity.
        """
        rewards = self._config
        entry   = rewards.rarity_rewards.resolve(print_.card.rarity)

        xp: int = 0
        earnings: CurrencyAmounts = {}

        if entry is not None:
            multiplier = rewards.variant_multipliers.resolve(print_.variant).roll(self._rng)
            xp = round(entry.xp.roll(self._rng) * multiplier)
            earnings = {
                currency: round(value.roll(self._rng) * multiplier)
                for currency, value in entry.currencies.items()
            }

        for currency, amount in rewards.variant_rewards.resolve(print_.variant).items():
            earnings[currency] = earnings.get(currency, 0) + amount

        return xp, earnings

    # ── Bonuses ───────────────────────────────────────────────────────────────

    def _apply_bonuses(
        self,
        context:  BonusContext,
        earnings: CurrencyAmounts,
    ) -> list[tuple[str, int]]:
        """
        Roll every triggered bonus, adding its currency into `earnings`.

        Mutates `earnings` in place; the XP comes back separately.

        Returns
        -------
        `list[tuple[str, int]]`
            Each fired bonus's name and XP, in evaluation order.
        """
        fired: list[tuple[str, int]] = []

        for name in self.BONUS_ORDER:
            bonus = getattr(self._config.bonus_rewards, name, None)
            if bonus is None:
                continue
            if not self._triggered(name, bonus, context):
                continue

            bonus_xp = int(bonus.xp.roll(self._rng))
            for currency, value in bonus.currencies.items():
                earnings[currency] = earnings.get(currency, 0) + int(value.roll(self._rng))

            fired.append((name, bonus_xp))

        return fired

    def _triggered(
        self,
        name:    str,
        bonus:   RewardEntry,
        context: BonusContext,
    ) -> bool:
        """
        Whether a named bonus fires for this draw.

        `name` must be one of `BONUS_ORDER`, and narrows `bonus` at
        runtime: `draw_count` has `.every`, `lucky_draw` has `.chance`.
        An unrecognised name logs and does not fire.
        """
        match name:
            case "new_card":
                return context.is_new_card
            case "daily_draw":
                return context.is_first_today
            case "draw_count":
                # Guarded on a positive count as well as the modulo: a
                # player's first draw would otherwise satisfy `0 % every`
                # on a zero-based count and pay the milestone immediately.
                return (
                    context.total_draws > 0
                    and context.total_draws % bonus.every == 0
                )
            case "lucky_draw":
                return self._chance(bonus.chance)
            case _:
                LOG.warning(
                    "Bonus %r has no trigger — skipping. Add it to "
                    "RewardResolver._triggered.",
                    name,
                )
                return False

    def _chance(self, chance: float) -> bool:
        """Roll a probability, 0–1, through this resolver's rng."""
        source = self._rng if self._rng is not None else random
        return source.random() < chance
