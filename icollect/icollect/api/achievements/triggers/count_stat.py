from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    Literal,
)

from pydantic import (
    ConfigDict,
    BaseModel,
    Field,
)

from lib.enums import AchievementStat

from ..comparison import CountComparison

if TYPE_CHECKING:
    from ..types import AchievementProgress


__all__ = (
    "CountStatTrigger",
)


class CountStatTrigger(BaseModel):
    """
    Earned once one of a player's counters passes a target.

    Carries every "do X, N times" ladder on disk, whatever the action
    was: the counter is moved by the service that owns that action, so
    this reads one integer and compares it.

    Attributes
    ----------
    method : `Literal["count_stat"]`
        Picks this model out of the trigger union.
    stat : `AchievementStat`
        The counter to read.
    comparison : `CountComparison`
        How that counter is measured against `target`.
    target : `int`
        The figure it is measured against. At least one.
    """

    model_config = ConfigDict(extra="forbid")

    method:     Literal["count_stat"]
    stat:       AchievementStat
    comparison: CountComparison
    target:     int = Field(ge=1)

    # ── Evaluation ────────────────────────────────────────────────────────────

    def evaluate(self, progress: AchievementProgress, /) -> bool:
        """
        Return whether the player's counter has reached the target.

        Parameters
        ----------
        progress : `AchievementProgress`
            The player's standing, carrying this counter.

        Returns
        -------
        `bool`
            True when the achievement has been earned. A counter the
            progress does not carry reads as zero.
        """
        return self.comparison.compare(
            progress.stats.get(self.stat, 0),
            self.target,
        )
