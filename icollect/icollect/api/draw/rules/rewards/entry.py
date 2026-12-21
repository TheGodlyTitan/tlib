from __future__ import annotations

from pydantic import (
    BaseModel,
    Field
)
from utils.pydantic import (
    RangeMap,
    Range,
)
from lib.enums import Currency


class RewardEntry(BaseModel):
    """
    A bundle of XP and currency ranges granted on some trigger.

    Attributes
    ----------
    xp : `Range`
        Range of XP granted.
    currencies : `RangeMap[Currency]`
        Per-currency reward ranges granted. Currencies not listed
        default to zero.
    """
    xp: Range = Field(
        default_factory=Range.zero
    )

    currencies: RangeMap[Currency] = Field(
        default_factory=dict
    )