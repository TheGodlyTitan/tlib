from __future__ import annotations
from typing import Annotated

from pydantic import (
    BeforeValidator,
    ConfigDict,
    BaseModel,
)
from discord import Color

from lib.enums import PrintTier


__all__ = (
    "TierColorsConfig",
)


type TierColor = Annotated[Color, BeforeValidator(Color.from_str)]
"""An embed colour, written in config as a `#rrggbb` string."""


class TierColorsConfig(BaseModel):
    """
    The colour a draw result's embed takes, one per print tier.

    One field per `PrintTier` member, named after it in lower case,
    which is how `of` resolves a lookup. `PrintTier` documents what
    each tier means; this is only what it looks like.

    Parsed at load, not at the draw
    -------------------------------
    A malformed colour is a typo in a YAML file, and the moment to
    report it is startup. `Color.from_str` runs as a validator, so a
    bad value fails the config rather than the first draw that happens
    to roll that tier.
    """

    model_config = ConfigDict(arbitrary_types_allowed=True)

    tier_0: TierColor
    tier_1: TierColor
    tier_2: TierColor
    tier_3: TierColor
    tier_4: TierColor
    tier_5: TierColor
    tier_6: TierColor
    tier_7: TierColor
    tier_8: TierColor

    # ── Lookup ────────────────────────────────────────────────────────────────

    def of(self, tier: PrintTier, /) -> Color:
        """
        Return the colour configured for a tier.

        Parameters
        ----------
        tier : `PrintTier`
            The tier to colour.

        Returns
        -------
        `Color`
            Its colour. Every member has a field, so there is no
            fallback to reach for.
        """
        return getattr(self, tier.name.lower())
