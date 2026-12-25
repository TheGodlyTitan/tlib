"""
Draw
~~~~
The Discord half of a draw: the command, the reveal, the broadcast and
the challenge view. Writing the log down is `api.maintenance`'s.

`DrawView` and the cogs are not re-exported. They are `discord.ui` and
`commands.Cog`, so putting them on the root made importing this package
for its config load the client behind it.

The service is `icollect.api.draw`
----------------------------------
Everything that decides what a player gets lives there: the roller, the
reward resolver, the pity floor, the recency filter, the detector and
the rules they read. Nothing in this package decides a rate, a payout
or a threshold.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from .config import DrawCogConfig

if TYPE_CHECKING:
    from bot.client import BotClient


__version__ = "2.0.0"
__all__ = (
    "DrawCogConfig",
    "setup",
)


# ── Setup ─────────────────────────────────────────────────────────────────────

async def setup(bot: BotClient) -> None:
    """
    Register the draw extension's cogs with the bot.

    Parameters
    ----------
    bot : `BotClient`
        The bot instance to register cogs against.
    """
    from .commands import DrawCommands

    await bot.add_cog(DrawCommands(bot, bot.app_config.api.draw))
