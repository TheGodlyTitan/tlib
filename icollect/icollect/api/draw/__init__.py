"""
Draw
~~~~
A draw, end to end: the roll against the pool, the pity floor, the
recency filter, what the player is paid for it, and the writes that
record it.

`DrawRoller` picks the print, `RewardResolver` decides the payout,
`BotDetector` scores the cadence, `ChallengeRegistry` owns the prompt,
and `rules/` holds the settings all of that reads. `DrawService`
sequences them into one transaction.

How a draw is shown, and whether it is offered, stays with the cog, and
so do `DrawFeatureDisabled` and `ChallengeFailed` in `bot/errors.py`.
`DrawPoolUnavailable` is here because the roller raises it from inside a
service call.
"""
from __future__ import annotations

from .errors import *
from .rules import *
from .config import (
    CooldownConfig,
    DrawAPIConfig,
    BufferConfig,
)
from .types import (
    DiscardOutcome,
    RewardOutcome,
    BonusContext,
    RollOutcome,
    DrawResult,
    DrawEntry,
)
from .buffer import (
    DrawBuffer,
    draw_buffer,
)
from .antibot import (
    ChallengeRegistry,
    BotDetector,
    Suspicion,
    Challenge,
)
from .rewards import RewardResolver
from .rolling import DrawRoller
from .service import DrawService


__version__ = "2.0.0"
__all__ = (
    "DrawAPIConfig",
    "CooldownConfig",
    "BufferConfig",
    "DrawService",
    "DrawRoller",
    "RewardResolver",
    "DrawBuffer",
    "draw_buffer",
    "ChallengeRegistry",
    "BotDetector",
    "Suspicion",
    "Challenge",
    "DiscardOutcome",
    "RewardOutcome",
    "BonusContext",
    "RollOutcome",
    "DrawResult",
    "DrawEntry",
    "DrawError",
    "DrawPoolInconsistencyError",
    "MaxAttemptsReached",
    "CopyNotDiscardable",
    "DrawPoolUnavailable",
)
