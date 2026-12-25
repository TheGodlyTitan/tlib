"""
Leveling
~~~~~~~~
The Discord half of leveling: `/level`, the button a profile puts on the
page, and the level-up announcement. `requires_unlock`, the check other
features gate behind, is `icollect.bot.checks`, and the embed it
refuses with went to `icollect.bot.embeds` with it.

The progression itself is not here. `LevelingService`, `PlayerProgression`
and `XPGrant` live in `icollect.api.leveling`, which `draw` imports to
grant XP on a draw without reaching through a cog to do it.

What this package exports
-------------------------
`LevelingCogConfig` and `setup`, and nothing else. The embeds are
Discord code, so a cog that wants one imports it from the module that
defines it:

```python
from bot.checks import requires_unlock
from bot.embeds import LevelUpEmbed
```

`LevelingCogConfig` stays here rather than moving down with the service.
`toggleable_extensions` finds the admin panel's switch by walking
`DiscordConfig` for a field with an `enabled`, so a section that moved
off it would take the feature out of the panel, and `bar_width` is a
drawing width that only an embed reads.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from .config import LevelingCogConfig

if TYPE_CHECKING:
    from bot.client import BotClient


__version__ = "2.0.0"
__all__ = (
    "LevelingCogConfig",
    "setup",
)


# ── Setup ─────────────────────────────────────────────────────────────────────

async def setup(bot: BotClient) -> None:
    """
    Register the leveling extension's cog.

    No context menu, unlike the other player-facing extensions. A menu
    is aimed at another player by definition and this page is private
    to its owner, so there is nothing for one to open.

    Parameters
    ----------
    bot : `BotClient`
        The bot instance to register against.
    """
    from .commands import LevelingCommands

    config = bot.app_config.discord.leveling

    await bot.add_cog(LevelingCommands(bot, config))
