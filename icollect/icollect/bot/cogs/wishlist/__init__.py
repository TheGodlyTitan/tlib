"""
Wishlist
~~~~~~~~
The prints a player is looking for, advertised to anyone who can read
their profile. One row per print, so wanting three prints of one card
is three wishes.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from .config import (
    MAX_SELECT_OPTIONS,
    WishlistCogConfig,
)

if TYPE_CHECKING:
    from bot.client import BotClient


__version__ = "1.0.0"
__all__ = (
    "MAX_SELECT_OPTIONS",
    "WishlistCogConfig",
    "setup",
)


# ── Setup ─────────────────────────────────────────────────────────────────────

async def setup(bot: BotClient) -> None:
    """
    Register the wishlist extension's cog and its context menu.

    The menu is added to the tree directly because discord.py collects
    no context menu from a cog body. Nothing removes it again: no path
    in this project unloads an extension, and the admin switch disables
    one in place rather than unloading it.

    Parameters
    ----------
    bot : `BotClient`
        The bot instance to register against.
    """
    from .commands import WishlistCommands
    from .context_menu import build_wishlist_menu

    cog = WishlistCommands(bot, bot.app_config.discord.wishlist)

    await bot.add_cog(cog)
    bot.tree.add_command(build_wishlist_menu(cog))
