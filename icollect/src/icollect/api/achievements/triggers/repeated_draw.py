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

if TYPE_CHECKING:
    from ..types import AchievementProgress


__all__ = (
    "RepeatedDrawTrigger",
)


class RepeatedDrawTrigger(BaseModel):
    """
    Earned by drawing a card the player drew again recently.

    The window is draws rather than days, so somebody who draws once a
    week is judged over the same hundred draws as somebody who draws
    all evening. A card with several prints counts as the one card:
    the player is being told they have seen this before, and a second
    print of it is the same card.

    The draw being judged is not in the window: it sits in `DrawBuffer`
    until the flush writes it, so what is read is the draws before it.
    The same buffering means a repeat inside the unflushed tail is
    missed, and the next repeat is what earns it.

    Attributes
    ----------
    method : `Literal["repeated_draw"]`
        Picks this model out of the trigger union.
    window : `int`
        How many of the player's previous draws to look through. At
        least one.
    """

    model_config = ConfigDict(extra="forbid")

    method: Literal["repeated_draw"]
    window: int = Field(ge=1)

    # ── Evaluation ────────────────────────────────────────────────────────────

    def evaluate(self, progress: AchievementProgress, /) -> bool:
        """
        Return whether the card drawn is in the recent window.

        Parameters
        ----------
        progress : `AchievementProgress`
            The player's standing. Its `recent_cards` is newest first
            and covers at least this window.

        Returns
        -------
        `bool`
            True when the achievement has been earned. False for an
            event that produced no card, which no draw does.
        """
        card_id = progress.event.card_id

        if card_id is None:
            return False

        return card_id in progress.recent_cards[:self.window]
