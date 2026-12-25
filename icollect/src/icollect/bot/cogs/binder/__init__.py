"""
Binder
~~~~~~
The cards a player owns, navigated series to expansion to card. One
entry per card, and a card's page reports the copies held in total and
per print.

`BinderView` is not re-exported. It is a `discord.ui.View`, so putting
it on the root made importing this package for its config load
`icollect.bot.ui` and the client behind it. The cogs import it from
`.view`.

The service is `icollect.api.collection`
----------------------------------------
This package is the Discord half: the commands, the selects and the
pages that draw a collection as a binder, over the embeds in
`icollect.bot.embeds`. `CollectionService`
answers what a player owns and knows nothing about either.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from .config import BinderCogConfig

if TYPE_CHECKING:
    from bot.client import BotClient


__version__ = "2.2.0"
__all__ = (
    "BinderCogConfig",
    "setup",
)


# ── Setup ─────────────────────────────────────────────────────────────────────

async def setup(bot: BotClient) -> None:
    """
    Register the binder extension's cog and its context menu.

    The menu is added to the tree directly because discord.py collects
    no context menu from a cog body. Nothing removes it again: no path
    in this project unloads an extension, and the admin switch disables
    one in place rather than unloading it.

    Parameters
    ----------
    bot : `BotClient`
        The bot instance to register against.
    """
    from .commands import BinderCommands
    from .context_menu import build_binder_menu

    config = bot.app_config.discord.binder
    cog    = BinderCommands(bot, config)

    await bot.add_cog(cog)
    bot.tree.add_command(build_binder_menu(cog))
