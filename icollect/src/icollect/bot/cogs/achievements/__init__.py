"""
Achievements
~~~~~~~~~~~~
The Discord half of achievements: `/achievements`, and the button a
profile puts on the page.

Nothing here earns one. `AchievementService` decides what an action
earned and records it, and the draw cog is what asks after a draw.
This package only shows a player what they hold.

What this package exports
-------------------------
`AchievementsCogConfig` and `setup`, and nothing else. The config is
the master switch alone: a definition is a rule a second client would
have to agree about, so every one of them is `AchievementsAPIConfig`
in `icollect.api.achievements`. The embed and the page are Discord
code, so a cog that wants one imports it from the module that defines
it:

```python
from bot.embeds import AchievementsEmbed
from bot.ui import AchievementsView
```
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from .config import AchievementsCogConfig

if TYPE_CHECKING:
    from bot.client import BotClient


__version__ = "1.1.0"
__all__ = (
    "AchievementsCogConfig",
    "setup",
)


# ── Setup ─────────────────────────────────────────────────────────────────────

async def setup(bot: BotClient) -> None:
    """
    Register the achievements extension's cog.

    No context menu, unlike the player-facing extensions that have
    one. A menu is aimed at another player by definition, and this
    page carries the hints for what its reader has not earned yet, so
    there is nothing for one to open.

    Parameters
    ----------
    bot : `BotClient`
        The bot instance to register against.
    """
    from .commands import AchievementCommands

    config = bot.app_config.discord.achievements

    await bot.add_cog(AchievementCommands(bot, config))
