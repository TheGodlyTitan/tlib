from __future__ import annotations
from typing import TYPE_CHECKING

from .config import CatalogCogConfig

if TYPE_CHECKING:
    from bot.client import BotClient


__version__ = "3.0.0"
__all__ = (
    "CatalogCogConfig",
    "setup",
)


# ── Setup ─────────────────────────────────────────────────────────────────────

async def setup(bot: BotClient) -> None:
    """
    Register the catalog extension.

    Parameters
    ----------
    bot : `BotClient`
        The bot to add the cog to.
    """
    from .commands import CatalogCommands

    await bot.add_cog(CatalogCommands(bot))
