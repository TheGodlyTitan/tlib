from __future__ import annotations
from typing import Annotated

from pydantic import (
    model_validator,
    ConfigDict,
    BaseModel,
    Field,
)

from utils.pydantic import (
    RangeMap,
    Range,
)
from lib.enums import Currency


__all__ = (
    "DailiesAPIConfig",
    "DailyReward",
    "CardReward",
)


class CardReward(BaseModel):
    """
    Card copies a reward grants, rolled from a pool.

    Attributes
    ----------
    pool : `str`
        The pool to roll, by the id `pools.yml` gives it.
        `ICollectConfig` checks it against that file at startup.
    count : `int`
        How many copies to roll, one roll each.
    """

    model_config = ConfigDict(extra="forbid")

    pool:  str = Field(min_length=1)
    count: int = Field(ge=1, le=5)


class DailyReward(BaseModel):
    """
    What one claim pays.

    A claim pays whichever kinds are set, and a reward setting none of
    them is refused at load.

    Attributes
    ----------
    xp : `Range`
        Experience granted, rolled per claim. Pays nothing by default.
    currency : `RangeMap[Currency]`
        Amount per currency, each rolled per claim. A currency left
        out pays nothing, and so does the empty default.
    cards : `CardReward` | `None`
        Card copies granted. `None` grants none.
    """

    model_config = ConfigDict(extra="forbid")

    xp:       Range              = Field(default_factory=Range.zero)
    currency: RangeMap[Currency] = Field(default_factory=dict)
    cards:    CardReward | None  = None

    # ── Validators ────────────────────────────────────────────────────────────

    @model_validator(mode="after")
    def validate_pays_something(self) -> DailyReward:
        """
        Check that the reward pays at least one of the three kinds.

        Raises
        ------
        `ValueError`
            If no XP, no currency and no cards are set.
        """
        if self.xp.max == 0 and not self.currency and self.cards is None:
            raise ValueError(
                "A daily reward pays nothing: set `xp`, `currency` or "
                "`cards` on it, or leave the entry out.",
            )

        return self


class DailiesAPIConfig(BaseModel):
    """
    What a daily claim pays, and what each ladder adds to it.

    Every figure is a `Range`, so an operator writes `[20, 40]` for a
    spread and `20` for a fixed amount. Nothing here is stored on a
    claim, so retuning a figure changes the next payout and needs no
    migration.

    Attributes
    ----------
    reward : `DailyReward`
        What every claim pays, whatever the streak and the month
        count.
    streaks : `dict[int, DailyReward]`
        What a streak pays on top, keyed by the run length that earns
        it. Sparse, and empty by default.
    milestones : `dict[int, DailyReward]`
        What a month's claim count pays on top, keyed by the count
        that earns it. Sparse, and empty by default.
    """

    model_config = ConfigDict(extra="forbid")

    reward: DailyReward

    streaks: dict[Annotated[int, Field(ge=2)], DailyReward] = Field(
        default_factory=dict,
    )
    milestones: dict[Annotated[int, Field(ge=1)], DailyReward] = Field(
        default_factory=dict,
    )

    # ── Rewards ───────────────────────────────────────────────────────────────

    @property
    def rewards(self) -> tuple[DailyReward, ...]:
        """Every reward defined here, the base one and both ladders."""
        return (
            self.reward,
            *self.streaks.values(),
            *self.milestones.values(),
        )
