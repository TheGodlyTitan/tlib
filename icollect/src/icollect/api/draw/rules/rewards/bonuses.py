from __future__ import annotations

from pydantic import (
    BaseModel,
    Field
)

from .entry import RewardEntry


__all__ = (
    "NewCardBonus",
    "DailyDrawBonus",
    "LuckyDrawBonus",
    "DrawCountBonus",
    "BonusRewards",
)


class NewCardBonus(RewardEntry):
    """Triggered the first time a player draws a card they don't own."""


class DailyDrawBonus(RewardEntry):
    """Triggered on the first draw of each calendar day."""


class DrawCountBonus(RewardEntry):
    """
    Triggered every N total draws for a player.

    Attributes
    ----------
    every : `int`
        Number of draws between each trigger of this bonus. Must be
        greater than 0.
    """

    every: int = Field(
        gt=0
    )


class LuckyDrawBonus(RewardEntry):
    """
    Triggered by chance on any draw.

    Attributes
    ----------
    chance : `float`
        Probability of this bonus triggering on any given draw, from
        0 (exclusive) to 1 (inclusive).
    """

    chance: float = Field(
        gt=0,
        le=1
    )


class BonusRewards(BaseModel):
    """
    All configured draw bonuses.

    Any field left `None` is a bonus that is not configured, and so
    disabled.
    """
    new_card:   NewCardBonus   | None = None
    daily_draw: DailyDrawBonus | None = None
    draw_count: DrawCountBonus | None = None
    lucky_draw: LuckyDrawBonus | None = None
    