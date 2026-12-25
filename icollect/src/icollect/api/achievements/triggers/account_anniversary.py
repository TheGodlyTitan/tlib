from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    Literal,
)

from pydantic import (
    ConfigDict,
    BaseModel,
)

if TYPE_CHECKING:
    from ..types import AchievementProgress


__all__ = (
    "AccountAnniversaryTrigger",
)


class AccountAnniversaryTrigger(BaseModel):
    """
    Earned by acting on the day of the year the account was created.

    The one trigger with no fields of its own: which day counts is the
    player's own registration date, so one definition says the same
    thing for everybody. The year is compared as well as the month and
    the day, so the day of registration itself earns nothing.

    Attributes
    ----------
    method : `Literal["account_anniversary"]`
        Picks this model out of the trigger union.
    """

    model_config = ConfigDict(extra="forbid")

    method: Literal["account_anniversary"]

    # ── Evaluation ────────────────────────────────────────────────────────────

    def evaluate(self, progress: AchievementProgress, /) -> bool:
        """
        Return whether the action fell on the account's anniversary.

        Parameters
        ----------
        progress : `AchievementProgress`
            The player's standing, carrying their registration date.

        Returns
        -------
        `bool`
            True when the achievement has been earned. False when the
            registration date is unknown, which is a player whose row
            has gone.
        """
        registered = progress.registered_at

        if registered is None:
            return False

        at = progress.at_local

        return (
            at.year > registered.year
            and (at.month, at.day) == (registered.month, registered.day)
        )
