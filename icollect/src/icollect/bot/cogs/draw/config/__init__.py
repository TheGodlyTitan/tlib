"""
Draw Config
~~~~~~~~~~~
How this client shows a draw, and whether it offers one. The settings
that decide what a player *gets* — the pool, the odds, the rewards,
the cooldown and the cadence scoring — are `icollect.api.draw`, read
by the roller, the reward resolver and the detector.

`DrawCogConfig` is this whole half, reached as
`app_config.discord.draw`, and it carries the admin switch the panel
discovers by reflection.
"""
from .draw import DrawCogConfig
from .reveal import RevealConfig
from .broadcast import BroadcastConfig
from .colors import TierColorsConfig


__all__ = (
    "DrawCogConfig",
    "RevealConfig",
    "BroadcastConfig",
    "TierColorsConfig",
)
