from __future__ import annotations
from typing import TYPE_CHECKING
import logging

import discord

if TYPE_CHECKING:
    from .client import BotClient
    from .config import CommandsConfig


LOG = logging.getLogger(__name__)


class CommandSyncer:
    """
    Syncs application commands to Discord according to config —
    guild-scoped sync for fast propagation, global sync, and
    one-time stale-command cleanup.
    """

    def __init__(self, bot: BotClient, config: CommandsConfig) -> None:
        self._bot    = bot
        self._config = config

    async def sync(self) -> None:
        """
        Run whichever sync steps are enabled by config, in order:
        clear stale global commands, sync to configured guilds, sync
        globally.
        """
        if self._config.clear_stale:
            await self._clear_stale()

        for guild_id in self._config.guild_ids:
            await self.sync_guild(guild_id)

        if self._config.global_sync:
            await self._sync_global()

    async def sync_guild(self, guild_id: int) -> None:
        """
        Sync commands to a single guild, for near-instant propagation.

        Parameters
        ----------
        guild_id : int
            The guild to sync commands to.
        """
        try:
            guild = discord.Object(id=guild_id)
            self._bot.tree.copy_global_to(guild=guild)
            synced = await self._bot.tree.sync(guild=guild)
            LOG.debug(
                "Synced %d command(s) to guild %d.", len(synced), guild_id,
            )
        except Exception:
            LOG.exception("Failed to sync commands to guild %d", guild_id)

    async def _sync_global(self) -> None:
        """
        Sync commands globally.
        """
        try:
            synced = await self._bot.tree.sync(guild=None)
            LOG.debug("Synced %d command(s) globally.", len(synced))
        except Exception:
            LOG.exception("Failed to sync application commands globally")

    async def _clear_stale(self) -> None:
        """
        Clear global commands — run once if duplicates were
        previously synced both ways.
        """
        self._bot.tree.clear_commands(guild=None)
        await self._bot.tree.sync(guild=None)
        LOG.warning("Cleared global commands as one-time cleanup.")