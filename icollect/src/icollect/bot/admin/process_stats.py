from __future__ import annotations
from typing import TYPE_CHECKING
import logging
import math

from discord import utils

from bot.features import extension_enabled, extension_name

from .types import (
    CommandStats,
    BotStats,
)

if TYPE_CHECKING:
    from api.content import Catalog
    from bot.client import BotClient


__all__ = (
    "ProcessStats",
)


LOG = logging.getLogger(__name__)


class ProcessStats:
    """
    Reads what the running Discord process knows about itself.

    Queries nothing: the process, the catalog and the pool manager
    already hold everything reported here, and the one service
    `bot_stats` opens is how it reaches the catalog rather than a read
    of its own. That is the operationally useful property, since these
    still answer when the database is the thing that is broken.

    Not a service, and not in `api/`
    --------------------------------
    Guild count, gateway latency, uptime, loaded extensions and command
    tallies are facts about one Discord client, not about the game. They
    used to be three methods on `AnalyticsService` beside five that read
    the game, which is what made that class need a `BotClient` to report
    a card count. `GameAnalyticsService` is the other half.

    Parameters
    ----------
    bot : `BotClient`
        The running client, read at the point of use.
    """

    def __init__(self, bot: BotClient) -> None:
        self._bot = bot

    # ── Bot ───────────────────────────────────────────────────────────────────

    async def bot_stats(self) -> BotStats:
        """
        Snapshot the running process.

        Returns
        -------
        `BotStats`
            The current state. The one service it opens reads the
            catalog, which is in memory, so nothing here queries.
        """
        bot = self._bot

        async with bot.api.content() as content:
            catalog = content.catalog

        return BotStats(
            guild_count      = len(bot.guilds),
            shard_count      = bot.shard_count or 1,
            latency_ms       = self._latency_ms(),
            uptime_seconds   = self._uptime_seconds(),
            extensions       = self._extension_states(),
            catalog_size_mb  = catalog.size_mb,
            catalog_build_ms = catalog.build_ms,
            catalog_counts   = self._catalog_counts(catalog),
            pool_states      = {
                pool_id: bot.pools.get_pool(pool_id).print_count
                for pool_id in bot.pools.pool_ids
            },
            icon_count       = bot.icons.total,
            icon_coverage    = bot.icons.coverage,
        )

    @staticmethod
    def _catalog_counts(catalog: Catalog) -> dict[str, int]:
        """Series, expansion, set, card and print totals in the catalog."""
        return {
            "Series":     len(catalog.series),
            "Expansions": len(catalog.expansions),
            "Sets":       len(catalog.sets),
            "Cards":      len(catalog.cards),
            "Prints":     len(catalog.prints),
        }

    def _latency_ms(self) -> float | None:
        """
        Websocket latency in milliseconds, or None before the first
        heartbeat. discord.py reports NaN there, which would otherwise
        render as "nan ms".
        """
        latency = self._bot.latency
        return None if math.isnan(latency) else latency * 1000

    def _uptime_seconds(self) -> float | None:
        """Seconds since ready, or None if the bot has not got there."""
        started = self._bot.started_at
        if started is None:
            return None
        return (utils.utcnow() - started).total_seconds()

    def _extension_states(self) -> dict[str, bool]:
        """
        Every loaded extension and whether it is currently enabled.

        Keyed on the extension name rather than the module path, because
        that is the name its config sits under and the name the controls
        panel toggles.
        """
        return {
            extension_name(path): extension_enabled(
                self._bot.app_config, extension_name(path),
            )
            for path in sorted(self._bot.extensions)
        }

    # ── Commands ──────────────────────────────────────────────────────────────

    def command_stats(self) -> CommandStats:
        """
        Read the in-memory command tally.

        Returns
        -------
        `CommandStats`
            Uses per command, descending, with the process start as the
            period they cover.
        """
        uses = self._bot.command_uses

        return CommandStats(
            uses  = dict(uses.most_common()),
            total = sum(uses.values()),
            since = self._bot.started_at,
        )
