from __future__ import annotations
from typing import TYPE_CHECKING
from collections import Counter
import logging

from discord.ext import commands
import discord

from lib.versioning import project_versions

from .extensions import ExtensionLoader
from .commands import CommandSyncer
from .icons import IconRegistry, register_core_domains
from .handler import handle_command_error
from .tree import ICollectTree

if TYPE_CHECKING:
    from contextlib import AbstractAsyncContextManager
    from datetime import datetime
    from discord       import app_commands
    from utils.logging import StartupReport
    from config        import ICollectConfig
    from database      import Database
    from pools         import PoolManager
    from api.core      import iCollectAPI
    from .config       import BotConfig


__all__ = (
    "BotClient",
)


LOG = logging.getLogger(__name__)

intents = discord.Intents.default()
intents.members = True


def _version_listing() -> str:
    """
    Render the version of every loaded project module as one block.

    Reports what `project_versions` can see when it is called, so the
    cogs are only in it after the extension loader has run. The
    package's own version is left out, since the startup report's
    header carries it.
    """
    versions = project_versions()
    versions.pop("icollect", None)
    width = max(map(len, versions), default=0)

    return "\n".join(
        f"  {name:<{width}}  {version}"
        for name, version in versions.items()
    )


class BotClient(commands.AutoShardedBot):
    """
    The core Discord bot client.

    Owns the icon registry and the extension/command lifecycle, and
    nothing else: the database, the content pipeline, the pools, the
    application config and the transaction boundary belong to the
    `iCollectAPI` it holds. Constructed from a fully-loaded,
    already-validated config, so this class performs no config loading
    or env-var access of its own.

    `db`, `pools`, `app_config` and `get_service` forward to the API,
    because `bot.pools` at the point of use is the convention every cog
    is written against. Content has no forwarding property: it is
    reached through `bot.api.content()`, like every other service.

    The catalog and the pools are both replaced at runtime. Admin
    tooling rebuilds the catalog from the database and the pools from
    that catalog without a restart, which means nothing may hold its
    own copy of either: open `bot.api.content()` and read `bot.pools`
    where the read happens, never capture them in a cog's `__init__`.

    Attributes
    ----------
    api : `iCollectAPI`
        The process-scoped handles and the transaction boundary.
    command_uses : `Counter[str]`
        How many times each application command has completed on this
        process, keyed by qualified name. Read by the admin panel's
        command analytics; reset by a restart.
    """

    def __init__(
        self,
        config: BotConfig,
        api:    iCollectAPI,
        report: StartupReport,
    ) -> None:

        super().__init__(
            command_prefix="/",
            intents=intents,
            tree_cls=ICollectTree,
        )

        self.config  = config
        self.api     = api
        self._report = report
        self.icons   = IconRegistry(self)
        register_core_domains(self.icons, config.icons.path)
        self.started_at: datetime | None = None

        # Tallied in memory rather than written to a table: the figure the
        # admin panel wants is "what is being used on this process", and a
        # restart resetting it is the honest answer to that question.
        self.command_uses: Counter[str] = Counter()

    # ── API ───────────────────────────────────────────────────────────────

    @property
    def db(self) -> Database:
        """The database handle, read from the API."""
        return self.api.database

    @property
    def app_config(self) -> ICollectConfig:
        """The loaded root config, read from the API."""
        return self.api.config

    @property
    def pools(self) -> PoolManager:
        """The draw pools, read from the API."""
        return self.api.pools

    @pools.setter
    def pools(self, manager: PoolManager) -> None:
        self.api.pools = manager

    def get_service[T](
        self,
        cls: type[T],
        **kwargs,
    ) -> AbstractAsyncContextManager[T]:
        """Forward to `iCollectAPI.get_service`, which owns the contract."""
        return self.api.get_service(cls, **kwargs)

    # ── Startup ───────────────────────────────────────────────────────────────

    async def start(self) -> None:
        token = self.config.token
        await super().start(token)
        
    async def setup_hook(self) -> None:
        report = self._report

        # Extensions load first: a loaded extension's setup(bot) may call
        # bot.icons.register() for its own icons, and that registration
        # has to exist before the one icons.load() call that reads it.
        await ExtensionLoader(self, self.config.extensions).load_all()
        loaded = len(self.extensions)
        report.record(
            "Extensions loaded", True, f"{loaded} extensions",
        )

        await self.icons.load()
        report.record(
            "Application icons loaded", True, f"{self.icons.total} icons",
        )

        settings = self.config.commands
        await CommandSyncer(self, settings).sync()
        synced = len(self.tree.get_commands())
        guilds = len(settings.guild_ids)
        report.record(
            "Slash commands synced",
            True,
            f"{synced} commands / {guilds} guilds",
        )

        # Logged before the report: a cog's version only reaches
        # `sys.modules` once the extension loader has imported it.
        LOG.debug("%s", _version_listing())

    async def on_ready(self) -> None:
        # Fires again on every resume. The report is the boot's last
        # line, so only the first one records and emits it, and uptime
        # keeps measuring from the first connection.
        if self.started_at is not None:
            return

        self.started_at = discord.utils.utcnow()
        self._report.record(
            "Discord Bot",
            True,
            f"{self.shard_count} Shards / ID: {self.user.id}",
        )
        self._report.emit()

    # ── Events ────────────────────────────────────────────────────────────────

    async def on_guild_join(self, guild: discord.Guild) -> None:
        """
        Sync commands to a guild the bot has just been added to.

        Only needed while commands are guild-scoped: with global sync
        enabled Discord propagates the global set to new guilds on its
        own, and a guild-scoped sync on top of it would register every
        command twice.

        Parameters
        ----------
        guild : `discord.Guild`
            The guild the bot just joined.
        """
        if self.config.commands.global_sync:
            return

        await CommandSyncer(self, self.config.commands).sync_guild(guild.id)

    async def on_app_command_completion(
        self,
        interaction: discord.Interaction,
        command:     app_commands.Command | app_commands.ContextMenu,
    ) -> None:
        """
        Log every successfully completed application command, across
        every cog, with the parameters it was invoked with.

        Fired automatically by discord.py after a command's callback
        returns without raising — replaces any per-cog invoke logging.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The interaction the command was invoked through.
        command : `app_commands.Command | app_commands.ContextMenu`
            The command that completed.
        """
        user = interaction.user
        name = getattr(command, "qualified_name", command.name)

        self.command_uses[name] += 1

        message = "User %s (%s) used '/%s'"
        args    = [user.name, user.id, name]

        details = getattr(interaction, "namespace", None)
        pairs = {
            key: value
            for key, value in (vars(details).items() if details else ())
            if not key.startswith("_")
        }
        if pairs:
            joined   = ", ".join(f"{key}={value}" for key, value in pairs.items())
            message += " (%s)"
            args.append(joined)

        LOG.info(message, *args)

    async def on_app_command_error(
        self,
        interaction: discord.Interaction,
        error:       app_commands.AppCommandError,
    ) -> None:
        """
        Last-resort handler for any app command error not already
        handled by the owning cog's cog_app_command_error.

        Cogs that recognize an error respond to it themselves and this
        method is never reached for those. Anything landing here is
        from a command with no cog-level handler at all, which is why
        it resolves rather than only logging: a cooldown on a bare
        command still deserves the embed that explains it.

        Parameters
        ----------
        interaction : discord.Interaction
            The interaction the failed command was invoked through.
        error : app_commands.AppCommandError
            The error that was raised.
        """
        await handle_command_error(interaction, error, self.icons)
