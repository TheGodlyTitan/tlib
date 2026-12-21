"""
Dailies
~~~~~~~
A reward for turning up, claimed once per UTC day, over a calendar of
the month so far.

The service is `icollect.api.dailies`
-------------------------------------
This package is the Discord half, and the switch is the whole of its
config. `DailyService` owns what a claim pays, when a streak continues
and which day a claim lands on, and knows nothing about any of this.

What a claim paid is revealed when it is claimed and at no other time,
so nothing here reads a reward figure. The board the page renders
carries none.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from .config import DailiesCogConfig

if TYPE_CHECKING:
    from bot.client import BotClient


__version__ = "1.0.0"
__all__ = (
    "DailiesCogConfig",
    "setup",
)


# ── Setup ─────────────────────────────────────────────────────────────────────

async def setup(bot: BotClient) -> None:
    """
    Register the dailies extension's cog.

    No context menu. A menu is aimed at another player or another
    message, and a claim pays whoever pressed it, so there is nothing
    for one to act on.

    Parameters
    ----------
    bot : `BotClient`
        The bot instance to register against.
    """
    from .commands import DailyCommands

    config = bot.app_config.discord.dailies

    await bot.add_cog(DailyCommands(bot, config))
