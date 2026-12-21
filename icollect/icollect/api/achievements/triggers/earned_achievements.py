from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    Annotated,
    Literal,
)

from pydantic import (
    ConfigDict,
    BaseModel,
    Field,
)

from ..comparison import MatchComparison

if TYPE_CHECKING:
    from ..types import AchievementProgress


__all__ = (
    "EarnedAchievementsTrigger",
)


class EarnedAchievementsTrigger(BaseModel):
    """
    Earned by holding other achievements.

    A capstone over several of them, which `requires` cannot express:
    that field names one prerequisite and gates a candidate on it,
    while this asks for a set and is the achievement itself. It reads
    nothing of its own, since what a player holds is read at the top
    of every evaluation anyway.

    Earned one action late. The set is what the player held when the
    evaluation started, so the achievement that completed it is not in
    there and their next action earns the capstone.

    Attributes
    ----------
    method : `Literal["earned_achievements"]`
        Picks this model out of the trigger union.
    comparison : `MatchComparison`
        ALL requires every id to be held; ANY requires one.
    ids : `frozenset[str]`
        The achievement ids looked for. Never empty, and every one of
        them is checked against the file by `AchievementsAPIConfig`.
    """

    model_config = ConfigDict(extra="forbid")

    method:     Literal["earned_achievements"]
    comparison: MatchComparison
    ids:        frozenset[Annotated[str, Field(min_length=1)]] = Field(
        min_length = 1,
    )

    # ── Evaluation ────────────────────────────────────────────────────────────

    def evaluate(self, progress: AchievementProgress, /) -> bool:
        """
        Return whether the player holds enough of these achievements.

        Parameters
        ----------
        progress : `AchievementProgress`
            The player's standing, carrying what they held before this
            evaluation.

        Returns
        -------
        `bool`
            True when the achievement has been earned.
        """
        return self.comparison.compare(
            achievement_id in progress.earned
            for achievement_id in self.ids
        )
