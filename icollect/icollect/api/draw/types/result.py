from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass

if TYPE_CHECKING:
    from datetime import datetime
    from lib.types import CurrencyAmounts
    from lib.enums import (
        NotifyTarget,
        PrintTier,
    )
    from api.leveling import XPGrant
    from database.models import CardCopy
    from api.content import (
        Print,
        Card,
        Set,
    )
    from .roll import RollOutcome
    from .reward import RewardOutcome


__all__ = (
    "DrawResult",
)


@dataclass(frozen=True, slots=True)
class DrawResult:
    """
    A completed draw: what was rolled, what it created, and what it paid.

    Attributes
    ----------
    copy : `CardCopy`
        The copy the draw issued. Carries the tag and print sequence the
        player is shown.
    roll : `RollOutcome`
        The selection: print, odds, pool, pity, retries.
    reward : `RewardOutcome`
        The payout: XP, currency, resulting balances, bonuses fired.
    owned_count : `int`
        Copies of this card the player now owns, including this one.
    total_drawn : `int`
        Times the player has drawn this card, including this draw. Counted
        from the log rather than from owned copies, so it still counts a
        copy that was traded away or deleted.
    owned_prints : `int`
        Copies of this exact print the player now owns, including this
        one. `owned_count` is the same figure for the card, which a
        card printed in several sets answers differently.
    drawn_at : `datetime`
        When the draw happened, as the log entry records it.
    """

    copy:   CardCopy
    roll:   RollOutcome
    reward: RewardOutcome

    owned_count:  int
    total_drawn:  int
    owned_prints: int
    drawn_at:     datetime

    # ── Roll ──────────────────────────────────────────────────────────────────

    @property
    def print(self) -> Print:
        """The print that was drawn."""
        return self.roll.print

    @property
    def card(self) -> Card:
        """The card that print belongs to."""
        return self.roll.card

    @property
    def set(self) -> Set:
        """The set that card belongs to."""
        return self.roll.set

    @property
    def odds(self) -> float:
        """The print's odds in its pool at roll time."""
        return self.roll.odds

    @property
    def tier(self) -> PrintTier:
        """How hard the print was to hit, as a tier of its pool odds."""
        return self.roll.tier

    @property
    def pool_id(self) -> str:
        """The pool the print came from."""
        return self.roll.pool_id

    @property
    def was_pity(self) -> bool:
        """Whether the pity pool produced this draw."""
        return self.roll.was_pity

    # ── Reward ────────────────────────────────────────────────────────────────

    @property
    def xp(self) -> int:
        """XP granted for this draw."""
        return self.reward.xp

    @property
    def earnings(self) -> CurrencyAmounts:
        """Currency granted for this draw."""
        return self.reward.earnings

    @property
    def new_balances(self) -> CurrencyAmounts:
        """The player's resulting balance for each currency granted."""
        return self.reward.new_balances

    @property
    def bonuses(self) -> tuple[str, ...]:
        """Names of the bonuses that fired."""
        return self.reward.bonuses

    @property
    def level_up(self) -> XPGrant | None:
        """
        The level-up this draw's XP earned, or `None`.

        Also `None` on a real level-up the player has muted, so a caller
        can announce whatever is here without a second check.
        """
        return self.reward.level_up

    @property
    def level_up_target(self) -> NotifyTarget:
        """Where the player asked to hear about a level-up."""
        return self.reward.level_up_target

    # ── Display ───────────────────────────────────────────────────────────────

    @property
    def is_new_card(self) -> bool:
        """
        Whether this draw was the player's first copy of the card.

        Read off ownership, so a card drawn and traded away is new again.
        """
        return self.owned_count <= 1

    @property
    def is_duplicate_print(self) -> bool:
        """
        Whether the player already owned a copy of this print.

        Read off ownership rather than the log: holding two, not seeing two.
        """
        return self.owned_prints > 1
