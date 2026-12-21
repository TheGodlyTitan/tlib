"""
Profile
~~~~~~~
A player's standing: level, balance, collection and draw activity, from
three entry points onto one renderer.

The service is `icollect.api.profiles`
--------------------------------------
This package is the Discord half, and what is left of it is the
command and the context menu. `ProfileView` is `bot.ui`, with every
other view, and `ProfileSection` — the one method a cog offers to
appear on a profile — went with it to `bot.ui.types`: the protocol
describes what the view asks for, and no cog imports it to satisfy it.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from .config import ProfileCogConfig

if TYPE_CHECKING:
    from bot.client import BotClient


__version__ = "1.0.0"
__all__ = (
    "ProfileCogConfig",
    "setup",
)


# ── Setup ─────────────────────────────────────────────────────────────────────

async def setup(bot: BotClient) -> None:
    """
    Register the profile extension's cog and its context menu.

    The menu is added to the tree directly because discord.py collects
    no context menu from a cog body. Nothing removes it again: no path
    in this project unloads an extension, and the admin switch disables
    one in place rather than unloading it.

    Parameters
    ----------
    bot : `BotClient`
        The bot instance to register against.
    """
    from .commands import ProfileCommands
    from .context_menu import build_profile_menu

    cog = ProfileCommands(bot, bot.app_config.discord.profile)

    await bot.add_cog(cog)
    bot.tree.add_command(build_profile_menu(cog))
