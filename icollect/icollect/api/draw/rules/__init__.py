"""
Draw Rules
~~~~~~~~~~
The settings a draw's outcome is decided by: the pity curve, the
recency window, what a discard pays and what a draw rewards, and the
heuristics that decide a cadence looks scripted.

`DrawAPIConfig` composes these, and only these decide what a player
gets. How a draw is shown, and whether it is offered, stays in the cog's
config. `ChallengeConfig` is the exception: it is defined here because
`ChallengeRegistry` reads it and nothing under `api/` may import the
client layer, but `DrawCogConfig` composes it.
"""
from __future__ import annotations

from .discard import DiscardConfig
from .pity import PityConfig
from .recency import (
    RecencyConfig,
    RecencyWindow,
)
from .antibot import (
    AntiBotConfig,
    HeuristicsConfig,
    ChallengeConfig,
)
from .rewards import (
    VariantMultipliers,
    VariantRewards,
    DrawCountBonus,
    LuckyDrawBonus,
    DailyDrawBonus,
    RarityRewards,
    RewardsConfig,
    NewCardBonus,
    BonusRewards,
    RewardEntry,
)


__all__ = (
    "DiscardConfig",
    "PityConfig",
    "RecencyConfig",
    "RecencyWindow",
    "AntiBotConfig",
    "HeuristicsConfig",
    "ChallengeConfig",
    "RewardsConfig",
    "RewardEntry",
    "RarityRewards",
    "VariantMultipliers",
    "VariantRewards",
    "BonusRewards",
    "NewCardBonus",
    "DailyDrawBonus",
    "DrawCountBonus",
    "LuckyDrawBonus",
)
