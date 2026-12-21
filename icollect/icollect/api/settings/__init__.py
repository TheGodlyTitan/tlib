"""
Settings
~~~~~~~~
A player's preferences: what each setting is, what it currently reads,
and what a change to one is allowed to be.

Reads `icollect.database` and `icollect.lib.enums`. No client import at
all.
"""
from __future__ import annotations

from .types import PlayerSettings
from .service import SettingsService


__version__ = "2.0.0"
from .config import SettingsAPIConfig


__all__ = (
    "SettingsAPIConfig",
    "SettingsService",
    "PlayerSettings",
)
