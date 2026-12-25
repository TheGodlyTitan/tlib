"""
Dailies
~~~~~~~
A reward for turning up, claimed once per day in the player's own
zone, authored in `config/api/dailies.yml`.

A claim pays the base reward, the streak tier the run has reached and
the milestone the month's count landed on, each a `DailyReward`. What
a claim paid is readable only from the claim that paid it.

Reads `icollect.database` and `icollect.lib`, and knows nothing about
Discord.
"""
from __future__ import annotations

from .config import (
    DailiesAPIConfig,
    DailyReward,
    CardReward,
)
from .errors import (
    AlreadyClaimedError,
    DailyError,
)
from .types import (
    GrantedCard,
    ClaimResult,
    DailyBoard,
)
from .rewards import (
    DailyRewardResolver,
    ResolvedReward,
)
from .service import DailyService


__version__ = "1.1.0"
__all__ = (
    "DailyRewardResolver",
    "AlreadyClaimedError",
    "DailiesAPIConfig",
    "ResolvedReward",
    "DailyService",
    "ClaimResult",
    "GrantedCard",
    "DailyReward",
    "DailyBoard",
    "CardReward",
    "DailyError",
)
