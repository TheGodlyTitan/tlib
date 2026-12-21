"""
Achievements
~~~~~~~~~~~~
What a player has earned by playing, defined in
`config/api/achievements.yml` and validated at startup. A definition
names one trigger method and the fields that method needs.

Reads `icollect.database`, `icollect.api.content` and `icollect.lib`, and
knows nothing about Discord: what a player is told about an
achievement is the caller's business.
"""
from __future__ import annotations

from .comparison import (
    CountComparison,
    MatchComparison,
)
from .triggers import (
    EarnedAchievementsTrigger,
    AccountAnniversaryTrigger,
    RepeatedDrawTrigger,
    SeenPokedexTrigger,
    AchievementTrigger,
    TimeWindowTrigger,
    DayStreakTrigger,
    CountStatTrigger,
)
from .config import (
    AchievementsAPIConfig,
    AchievementDefinition,
    AchievementReward,
)
from .types import (
    AchievementProgress,
    AchievementEntry,
    AchievementBoard,
    AchievementEvent,
)
from .index import (
    AchievementIndex,
    achievement_index,
    configure_index,
)
from .service import AchievementService


__version__ = "1.1.0"
__all__ = (
    "EarnedAchievementsTrigger",
    "AccountAnniversaryTrigger",
    "AchievementDefinition",
    "AchievementProgress",
    "RepeatedDrawTrigger",
    "SeenPokedexTrigger",
    "AchievementEntry",
    "AchievementBoard",
    "AchievementTrigger",
    "AchievementsAPIConfig",
    "AchievementService",
    "AchievementReward",
    "AchievementEvent",
    "AchievementIndex",
    "achievement_index",
    "configure_index",
    "TimeWindowTrigger",
    "DayStreakTrigger",
    "CountStatTrigger",
    "CountComparison",
    "MatchComparison",
)
