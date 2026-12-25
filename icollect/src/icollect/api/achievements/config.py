from __future__ import annotations
from typing import Annotated

from pydantic import (
    model_validator,
    ConfigDict,
    BaseModel,
    Field,
)

from utils.pydantic import validate_unique
from lib.enums import (
    AchievementDifficulty,
    AchievementGroup,
    Currency,
)

from .triggers import (
    EarnedAchievementsTrigger,
    AchievementTrigger,
)


__all__ = (
    "AchievementsAPIConfig",
    "AchievementDefinition",
    "AchievementReward",
)


class AchievementReward(BaseModel):
    """
    What earning an achievement pays.

    Attributes
    ----------
    xp : `int`
        Experience granted, through the levelling curve so a level
        crossing is noticed. Zero by default.
    currency : `dict[Currency, int]`
        Amount per currency, each above zero. Empty by default.
    """

    model_config = ConfigDict(extra="forbid")

    xp:       int = Field(default=0, ge=0)
    currency: dict[Currency, Annotated[int, Field(gt=0)]] = Field(
        default_factory=dict,
    )


class AchievementDefinition(BaseModel):
    """
    One achievement, as an operator writes it.

    Everything a player is shown, plus the one trigger that decides
    whether they have earned it. The trigger is a discriminated union
    over `method`, so the fields a definition must carry follow from
    the method it names and are checked here at startup. `group`,
    `difficulty` and `hidden` place, label and conceal the entry on
    the page, and none of them feeds evaluation.

    Attributes
    ----------
    id : `str`
        Unique across the file, and the key an earned row is written
        under.
    name : `str`
        What the player is shown.
    description : `str`
        The hint the player is shown.
    group : `AchievementGroup`
        Which area of the game the entry is listed under.
    difficulty : `AchievementDifficulty`
        How hard it is to earn. Written by name in the YAML.
    hidden : `bool`
        Whether the name and description stay concealed until earned.
    trigger : `AchievementTrigger`
        What decides the achievement has been earned.
    requires : `str` | `None`
        The id of an achievement that must be earned first. None makes
        this one reachable from the start, and `AchievementsAPIConfig`
        checks it names a definition in the file.
    reward : `AchievementReward` | `None`
        What earning it pays. None pays nothing.
    """

    model_config = ConfigDict(extra="forbid")

    id:          str                   = Field(min_length=1)
    name:        str                   = Field(min_length=1)
    description: str                   = Field(min_length=1)
    group:       AchievementGroup
    difficulty:  AchievementDifficulty
    trigger:     AchievementTrigger

    hidden:   bool                     = False
    requires: str | None               = None
    reward:   AchievementReward | None = None


class AchievementsAPIConfig(BaseModel):
    """
    Every achievement the game defines.

    Loaded as part of `ICollectConfig`, which resolves
    `config/api/achievements.yml` and substitutes its contents here,
    so a malformed definition fails startup rather than a player's
    draw. Definitions load and validate whichever way the client's own
    switch (`AchievementsCogConfig` on `DiscordConfig`) is set.

    Attributes
    ----------
    definitions : `list[AchievementDefinition]`
        Every achievement, in file order. Empty is valid and means
        nothing can be earned.
    """

    definitions: list[AchievementDefinition] = Field(default_factory=list)

    # ── Validators ────────────────────────────────────────────────────────────

    @model_validator(mode="after")
    def validate_unique_ids(self) -> AchievementsAPIConfig:
        """Ensure no two definitions share the same id."""
        validate_unique(
            self.definitions,
            key   = lambda defn: defn.id,
            label = "achievement id",
        )
        return self

    @model_validator(mode="after")
    def validate_prerequisites(self) -> AchievementsAPIConfig:
        """
        Ensure every `requires` names a definition in this file, and
        none names itself.
        """
        known   = {defn.id for defn in self.definitions}
        unknown = sorted(
            f"{defn.id} -> {defn.requires}"
            for defn in self.definitions
            if defn.requires is not None and defn.requires not in known
        )
        if unknown:
            names = ", ".join(unknown)
            raise ValueError(
                f"'requires' must name a defined achievement, unknown: "
                f"{names}",
            )

        looping = sorted(
            defn.id
            for defn in self.definitions
            if defn.requires == defn.id
        )
        if looping:
            names = ", ".join(looping)
            raise ValueError(
                f"an achievement cannot require itself: {names}",
            )

        return self

    @model_validator(mode="after")
    def validate_capstones(self) -> AchievementsAPIConfig:
        """
        Ensure every `earned_achievements` trigger names definitions
        in this file, and none of them names its own holder.

        A capstone that named itself could never be satisfied: the set
        is read before the achievement is granted.
        """
        known = {defn.id for defn in self.definitions}
        broken: list[str] = []

        for defn in self.definitions:
            trigger = defn.trigger

            if not isinstance(trigger, EarnedAchievementsTrigger):
                continue

            broken.extend(
                f"{defn.id} -> {wanted}"
                for wanted in sorted(trigger.ids)
                if wanted not in known or wanted == defn.id
            )

        if broken:
            names = ", ".join(sorted(broken))
            raise ValueError(
                f"'ids' must name other defined achievements, broken: "
                f"{names}",
            )

        return self
