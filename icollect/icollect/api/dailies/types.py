from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import (
    dataclass,
    field,
)
from zoneinfo import ZoneInfo

if TYPE_CHECKING:
    from datetime import date
    from database.models import CardCopy
    from lib.types import CurrencyAmounts
    from api.content import (
        Print,
        Card,
    )


__all__ = (
    "GrantedCard",
    "DailyBoard",
    "ClaimResult",
)


# ── The Board ─────────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class DailyBoard:
    """
    What a player's dailies screen is drawn from.

    Carries no currency amount, XP figure or card, so a screen built
    from this cannot leak what a claim pays. Every field is measured
    from `today`, read once in `timezone`, so a board that outlives
    the day it was read goes stale rather than wrong.

    Attributes
    ----------
    today : `date`
        The day the board was read on, in `timezone`.
    timezone : `ZoneInfo`
        The zone every day on this board is measured in, from the
        player's `ACCOUNT_TIMEZONE`. Defaults to UTC, which is what a
        board for a non-ACTIVE account carries.
    registered_on : `date`
        The day the player registered. Earlier days had no claim to
        miss.
    claimed_days : `frozenset[date]`
        The days claimed inside `today`'s calendar month, and no
        others.
    streak : `int`
        The run length currently held. Zero for a player who has never
        claimed, and zero again once a day is missed.
    longest_streak : `int`
        The longest run ever held. Never falls when a day is missed.
    total : `int`
        Claims over the player's lifetime.
    month_claims : `int`
        Claims inside `today`'s calendar month, which the milestone
        ladder is measured against.
    milestones : `tuple[int, ...]`
        Every configured milestone threshold, ascending. The counts
        alone: what each one pays is not readable here.
    """

    today:         date
    registered_on: date

    timezone:       ZoneInfo        = ZoneInfo("Etc/UTC")
    claimed_days:   frozenset[date] = field(default_factory=frozenset)
    streak:         int             = 0
    longest_streak: int             = 0
    total:          int             = 0
    month_claims:   int             = 0
    milestones:     tuple[int, ...] = ()

    # ── Reads ─────────────────────────────────────────────────────────────────

    @property
    def claimed_today(self) -> bool:
        """Whether the player has already claimed on `today`."""
        return self.today in self.claimed_days

    @property
    def next_milestone(self) -> int | None:
        """The lowest milestone threshold not reached, `None` past the last."""
        return next(
            (count for count in self.milestones if count > self.month_claims),
            None,
        )


# ── The Reveal ────────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class GrantedCard:
    """
    One card copy a claim minted, ready to render.

    Holds the copy row itself, which keeps answering after the
    service's transaction closes.

    Attributes
    ----------
    copy : `CardCopy`
        The issued copy, for its tag and its sequence number.
    print : `Print`
        The print it is of, resolved against the catalog.
    """

    copy:  CardCopy
    print: Print

    # ── Reads ─────────────────────────────────────────────────────────────────

    @property
    def card(self) -> Card:
        """The card the print belongs to."""
        return self.print.card

    @property
    def tag(self) -> str:
        """The copy's player-scoped tag."""
        return self.copy.tag


@dataclass(frozen=True, slots=True)
class ClaimResult:
    """
    What one claim paid, as the follow-up message reports it.

    The only value in the feature that carries a figure, and nothing
    reads it back after the reveal.

    Attributes
    ----------
    xp : `int`
        Experience granted. Zero when no reward in play paid any.
    earnings : `CurrencyAmounts`
        How much of each currency was credited. A currency that
        resolved to nothing is absent rather than zero.
    balances : `CurrencyAmounts`
        The player's balance after the credit, keyed the same as
        `earnings`.
    cards : `tuple[GrantedCard, ...]`
        The copies minted, in the order they were rolled. Empty when
        nothing in play paid a card.
    streak : `int`
        The run length this claim reached, at least 1.
    milestone : `int` | `None`
        The milestone threshold this claim landed on exactly, or
        `None` when it landed between two of them.
    board : `DailyBoard`
        The board as it stands after the claim.
    """

    xp:        int
    earnings:  CurrencyAmounts
    balances:  CurrencyAmounts
    streak:    int
    board:     DailyBoard
    cards:     tuple[GrantedCard, ...] = ()
    milestone: int | None              = None

    # ── Reads ─────────────────────────────────────────────────────────────────

    @property
    def is_milestone(self) -> bool:
        """Whether this claim landed on a milestone threshold."""
        return self.milestone is not None
