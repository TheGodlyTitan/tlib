"""
Settings
~~~~~~~~
A player's own preferences, one page per part of the game: a general
page for what belongs to no one feature, and a page per feature behind
a navigation select. The menu is this extension; the preferences
themselves live in `player_settings` and are read by whoever acts on
them.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from .config import SettingsCogConfig

if TYPE_CHECKING:
    from bot.client import BotClient


__version__ = "2.0.0"
__all__ = (
    "SettingsCogConfig",
    "setup",
)


# ── Setup ─────────────────────────────────────────────────────────────────────

async def setup(bot: BotClient) -> None:
    """
    Register the settings extension's cog.

    No context menu, like `leveling` and unlike the other player-facing
    extensions. A menu is aimed at another player by definition and
    every control here writes, so there is nothing for one to open.

    Parameters
    ----------
    bot : `BotClient`
        The bot instance to register against.
    """
    from .commands import SettingsCommands

    config = bot.app_config.discord.settings
    pages  = bot.app_config.api.settings
    ui     = bot.app_config.discord.ui

    # ui is optional, so we pass it through
    # If it's None, the TimezoneModal will fall back to the default enum-based modal
    await bot.add_cog(SettingsCommands(bot, config, pages, ui=ui))
