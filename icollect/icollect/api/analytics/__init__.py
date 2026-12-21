"""
Analytics
~~~~~~~~~
The figures the admin panels report about the game, and the simulator
that rolls a pool without recording anything.

Reads `icollect.database`, `icollect.api.content` and `icollect.pools`, and
imports no Discord client; figures about the running process live in
the admin cog instead. `DrawSimulator` opens no session, so it is not
constructed through `iCollectAPI.get_service`.
"""
from __future__ import annotations

from .types import (
    DatabaseStats,
    AccountStats,
    EconomyStats,
    ContentStats,
    DrawStats,
)
from .results import SimulationResult
from .service import GameAnalyticsService
from .simulator import (
    DrawSimulator,
    MAX_ROLLS,
)


__version__ = "1.0.0"
__all__ = (
    "GameAnalyticsService",
    "SimulationResult",
    "DrawSimulator",
    "MAX_ROLLS",
    "DatabaseStats",
    "AccountStats",
    "EconomyStats",
    "ContentStats",
    "DrawStats",
)
