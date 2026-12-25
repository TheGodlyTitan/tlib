"""
Achievement Triggers
~~~~~~~~~~~~~~~~~~~~
One module per trigger method, each a model stating its own field set
and nothing else's. `method` discriminates the union, so an unknown
method and a field missing from a known one are both reported by
validation at startup, against the definition that wrote them.

Two of them read a counter or the draw log and are keys the index
narrows by. The other five judge the action itself, or what the player
already holds, and are candidates on every event. See
`AchievementIndex`.
"""
from __future__ import annotations
from typing import Annotated

from pydantic import Field

from .earned_achievements import EarnedAchievementsTrigger
from .account_anniversary import AccountAnniversaryTrigger
from .repeated_draw       import RepeatedDrawTrigger
from .seen_pokedex        import SeenPokedexTrigger
from .time_window         import TimeWindowTrigger
from .day_streak          import DayStreakTrigger
from .count_stat          import CountStatTrigger


__all__ = (
    "EarnedAchievementsTrigger",
    "AccountAnniversaryTrigger",
    "RepeatedDrawTrigger",
    "SeenPokedexTrigger",
    "AchievementTrigger",
    "TimeWindowTrigger",
    "DayStreakTrigger",
    "CountStatTrigger",
)


type AchievementTrigger = Annotated[
    CountStatTrigger
    | SeenPokedexTrigger
    | TimeWindowTrigger
    | AccountAnniversaryTrigger
    | DayStreakTrigger
    | RepeatedDrawTrigger
    | EarnedAchievementsTrigger,
    Field(discriminator="method"),
]
"""Every trigger a definition may name, discriminated by `method`."""
