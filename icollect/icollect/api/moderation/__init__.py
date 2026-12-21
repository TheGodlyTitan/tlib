"""
Moderation
~~~~~~~~~~
The admin actions that change a player's standing: bans and unbans,
account deletion and restoration, and balance and XP adjustments.

Every action returns an `ActionResult` rather than raising or going
silent.

Reads `icollect.database`, and writes through `icollect.api.accounts`
and `icollect.api.economy`. No client import.
"""
from __future__ import annotations

from .results import ActionResult
from .records import PlayerRecord
from .service import ModerationService


__version__ = "1.0.0"
__all__ = (
    "ModerationService",
    "PlayerRecord",
    "ActionResult",
)
