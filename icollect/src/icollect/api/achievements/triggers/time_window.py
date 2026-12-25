from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    Literal,
)
from datetime import time

from pydantic import (
    model_validator,
    ConfigDict,
    BaseModel,
)

if TYPE_CHECKING:
    from ..types import AchievementProgress


__all__ = (
    "TimeWindowTrigger",
)


class TimeWindowTrigger(BaseModel):
    """
    Earned by acting inside a window of the clock.

    The window is a time of day rather than a date, so it comes round
    every day until the player is in it. What the player did does not
    matter: any action that raises an event inside the window earns
    it, which is what "draw in the first minute of the day" asks for.

    The clock is the player's own, read off
    `AchievementProgress.at_local`, so an operator writing `00:00` is
    writing midnight wherever the player lives.

    Attributes
    ----------
    method : `Literal["time_window"]`
        Picks this model out of the trigger union.
    start : `time`
        The first moment inside the window. Written `"00:00"`.
    end : `time`
        The first moment outside it. A window whose end is before its
        start runs over midnight.
    """

    model_config = ConfigDict(extra="forbid")

    method: Literal["time_window"]
    start:  time
    end:    time

    # ── Evaluation ────────────────────────────────────────────────────────────

    def evaluate(self, progress: AchievementProgress, /) -> bool:
        """
        Return whether the action happened inside the window.

        Parameters
        ----------
        progress : `AchievementProgress`
            The player's standing, read for `at_local` only.

        Returns
        -------
        `bool`
            True when the achievement has been earned. A window
            running over midnight is satisfied on either side of it.
        """
        at = progress.at_local.time()

        if self.start <= self.end:
            return self.start <= at < self.end

        return at >= self.start or at < self.end

    # ── Validation ────────────────────────────────────────────────────────────

    @model_validator(mode="after")
    def validate_window_is_open(self) -> TimeWindowTrigger:
        """
        Ensure the window holds at least one moment.

        An end equal to its start is a window nothing falls inside,
        which is an achievement nobody can earn.
        """
        if self.start == self.end:
            raise ValueError(
                f"'start' and 'end' must differ, both are {self.start}.",
            )

        return self
