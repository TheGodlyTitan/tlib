"""
Profiles
~~~~~~~~
A player's standing as one value: their level, balance, collection size
and draw activity, read in one pass.

Reads `icollect.database` and gates on `icollect.api.accounts`. No
client import at all.
"""
from __future__ import annotations

from .types import PlayerProfile
from .service import ProfileService


__version__ = "1.0.0"
__all__ = (
    "ProfileService",
    "PlayerProfile",
)
