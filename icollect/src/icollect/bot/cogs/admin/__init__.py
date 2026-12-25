"""
Admin
~~~~~
Admin and moderation tooling, behind the single `/admin` command.

One command opens one panel. Everything else here is what that panel is
made of: `AdminView` owns navigation and every action, `pages/` build the
embeds and components for each state, `services/` do the work, and
`types/` are the plain values passed between them.

Nothing in this package is imported by the rest of the bot except
`AdminCogConfig`, which `icollect/config.py` needs to validate
`config/discord/admin.yml`. Nothing else should be reaching in here.

The `is_admin` check and `NotAdminError` are not here. Both are
client code with no admin in them beyond a config list, so they live
with the other checks and the other refusals, in `icollect.bot.checks`
and `icollect.bot.errors`. Keeping them out also keeps importing this
package for its config from loading the whole client.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from .config import AdminCogConfig

if TYPE_CHECKING:
    from bot.client import BotClient


__version__ = "2.0.0"
__all__ = (
    "AdminCogConfig",
    "setup",
)


# ── Setup ─────────────────────────────────────────────────────────────────────

async def setup(bot: BotClient) -> None:
    """
    Register the admin extension's cog with the bot.

    Parameters
    ----------
    bot : `BotClient`
        The bot instance to register the cog against.
    """
    from .commands import AdminCommands

    await bot.add_cog(AdminCommands(bot, bot.app_config.discord.admin))
