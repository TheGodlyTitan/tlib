from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import (
    dataclass,
    field,
)

from lib.enums import NotifyTarget

if TYPE_CHECKING:
    from lib.types import CurrencyAmounts
    from api.leveling import XPGrant


__all__ = (
    "BonusContext",
    "RewardOutcome",
)


@dataclass(frozen=True, slots=True)
class BonusContext:
    """
    The facts a bonus trigger needs, gathered once before resolving.

    Passed as data so `RewardResolver` never touches the session.

    Attributes
    ----------
    owned_count : `int`
        Copies of the drawn card the player owns, including this one. 1
        means the card is new to them.
    total_draws : `int`
        The player's lifetime draw count, including this draw.
    is_first_today : `bool`
        Whether this is their first draw of the current UTC day.
    """

    owned_count:    int
    total_draws:    int
    is_first_today: bool

    # ── Properties ────────────────────────────────────────────────────────────

    @property
    def is_new_card(self) -> bool:
        """Whether the drawn card is one the player did not already own."""
        return self.owned_count <= 1


@dataclass(frozen=True, slots=True)
class RewardOutcome:
    """
    What a draw paid out, and why.

    Attributes
    ----------
    xp : `int`
        Total XP granted.
    earnings : `CurrencyAmounts`
        Total currency granted, per currency.
    new_balances : `CurrencyAmounts`
        The player's resulting balance for each currency granted. Absent
        for any currency that earned nothing — the draw did not read a
        balance it had no reason to write.
    bonuses : `tuple[str, ...]`
        Names of the bonuses that fired, in resolution order.
    level_up : `XPGrant` | `None`
        The grant that crossed a level threshold, or `None`. Also `None`
        on a real level-up the player has muted, so a caller can announce
        whatever is here without a second check.
    level_up_target : `NotifyTarget`
        Where the player asked for that announcement. `OFF` whenever
        `level_up` is `None`, so the two cannot disagree.
    """

    xp:       int = 0
    earnings: CurrencyAmounts = field(default_factory=dict)

    new_balances: CurrencyAmounts = field(default_factory=dict)
    bonuses:      tuple[str, ...] = ()

    level_up:        XPGrant | None = None
    level_up_target: NotifyTarget   = NotifyTarget.OFF

    # ── Properties ────────────────────────────────────────────────────────────

    @property
    def is_empty(self) -> bool:
        """Whether the draw paid nothing at all."""
        return not self.xp and not self.earnings

    @property
    def total_earned(self) -> int:
        """
        Every currency amount summed.

        For logging and the anti-automation signal, never for display.
        """
        return sum(self.earnings.values())
