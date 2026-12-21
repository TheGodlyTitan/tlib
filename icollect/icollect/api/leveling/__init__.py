"""
Leveling
~~~~~~~~
A player's progression: the level their XP resolves to, a bar toward
the next one, and the features they have unlocked. The only writer of
XP in the game, and the only place a level is worked out.
"""
from __future__ import annotations

from .curve import (
    xp_remaining_for_next_level,
    xp_into_current_level,
    xp_for_next_level,
    calculate_level,
    MAX_LEVEL,
)
from .types import (
    PlayerProgression,
    NextUnlock,
    XPGrant,
)
from .service import LevelingService


__version__ = "2.0.0"
from .config import LevelingAPIConfig


__all__ = (
    "LevelingAPIConfig",
    "xp_remaining_for_next_level",
    "xp_into_current_level",
    "xp_for_next_level",
    "calculate_level",
    "PlayerProgression",
    "LevelingService",
    "NextUnlock",
    "MAX_LEVEL",
    "XPGrant",
)
