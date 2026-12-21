from __future__ import annotations

from pydantic import (
    BaseModel,
    Field,
)


__all__ = (
    "LevelingCogConfig",
)


class LevelingCogConfig(BaseModel):
    """
    Leveling configuration for this client: the switch, and the bar.

    The unlock curve is not here. It is a rule every client honours
    and the API reads it, so it lives on `APIConfig.leveling` and is
    defined in `icollect.api.leveling`.

    One section rather than two
    ---------------------------
    The switch and the bar width were a `game` half and a `discord`
    half while the curve sat with them. With the curve on
    `APIConfig.leveling` the game half was the switch alone, and a
    switch over a Discord command belongs on the same section as the
    width of the bar that command draws.

    Attributes
    ----------
    enabled : `bool`
        Master switch for the extension. When False `/level` refuses
        and no button appears on a profile.
    bar_width : `int`
        How many cells the XP bar is drawn with. At least 2: a cell is
        a three-piece emoji, so the narrowest bar is its two end caps.
    """

    # ── Attributes ────────────────────────────────────────────────────────────

    enabled:   bool
    bar_width: int = Field(ge=2, le=40)
