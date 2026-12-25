from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    Literal,
)
from datetime import timedelta

from pydantic import (
    ConfigDict,
    BaseModel,
    Field,
)

if TYPE_CHECKING:
    from ..types import AchievementProgress


__all__ = (
    "DayStreakTrigger",
)


class DayStreakTrigger(BaseModel):
    """
    Earned by drawing on every one of the last few days.

    Counted backwards from the day the action happened, so the run has
    to reach today: a player who drew for a week and then stopped
    earns nothing later on, and the count starts again from the day
    they come back.

    "Day" is the player's own, read off `AchievementProgress.at_local`
    rather than off the event's UTC instant, and `active_days` is cut
    in the same zone. A week for a player in Auckland is therefore
    seven of their days and not seven of UTC's.

    Attributes
    ----------
    method : `Literal["day_streak"]`
        Picks this model out of the trigger union.
    target : `int`
        How many days in a row, counting the day of the action. At
        least two, because one day in a row is not a streak.
    """

    model_config = ConfigDict(extra="forbid")

    method: Literal["day_streak"]
    target: int = Field(ge=2)

    # ── Evaluation ────────────────────────────────────────────────────────────

    def evaluate(self, progress: AchievementProgress, /) -> bool:
        """
        Return whether the run of days reaches the target.

        Parameters
        ----------
        progress : `AchievementProgress`
            The player's standing. Its `active_days` covers at least
            the window this definition asks about, cut in the same
            zone `at_local` is.

        Returns
        -------
        `bool`
            True when the achievement has been earned. One missing day
            inside the run answers False.
        """
        day = progress.at_local.date()

        for _ in range(self.target):
            if day not in progress.active_days:
                return False

            day -= timedelta(days=1)

        return True
