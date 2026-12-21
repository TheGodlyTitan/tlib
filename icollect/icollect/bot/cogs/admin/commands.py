from __future__ import annotations
from typing import TYPE_CHECKING
import logging

from discord.ext import commands
from discord import app_commands
import discord

from bot.handler import handle_command_error
from bot.features import ExtensionGate
from bot.checks import (
    is_admin,
    defer,
)

from bot.ui import AdminView

if TYPE_CHECKING:
    from bot.client import BotClient
    from .config import AdminCogConfig


__all__ = (
    "AdminCommands",
)


LOG = logging.getLogger(__name__)


class AdminCommands(ExtensionGate, commands.Cog, name="admin"):
    """
    The `/admin` command: one entry point to every admin tool.

    One command rather than a group of them. The previous version had four
    subcommands and would have needed one more for every tool added, each
    with its own arguments to remember and its own place in an
    autocomplete list. A panel puts the whole surface behind a select,
    which is both fewer things to know and fewer registered commands to
    sync.

    Guards
    ------
    Two, in this order:

    1. `ExtensionGate` — is the admin extension enabled at all. Shared
       with every other extension, so the switch means the same thing
       here as it does for draws. It answers the interaction itself, which
       is what makes it work from a cog check that runs before `@defer`.
    2. `is_admin` — is the caller one of the configured admin IDs.

    The view carries a third: only the admin who opened a panel can drive
    its components.

    Why the config is captured
    --------------------------
    `self._config` is the same `AdminCogConfig` object as
    `bot.app_config.discord.admin`, not a copy — so the extension
    controls panel disabling admin takes effect here immediately, and
    there is no stale flag to reconcile.
    """

    def __init__(
        self,
        bot:    BotClient,
        config: AdminCogConfig,
    ) -> None:
        self._bot    = bot
        self._config = config

    # ── Error Handling ────────────────────────────────────────────────────────

    async def cog_app_command_error(
        self,
        interaction: discord.Interaction,
        error:       app_commands.AppCommandError,
    ) -> None:
        """
        Answer a failed invocation with the embed that explains it.

        `bot.handler` carries the whole of it, including why an error
        this cog does not recognise still has to be answered here.
        """
        await handle_command_error(interaction, error, self._bot.icons)

    # ── /admin ────────────────────────────────────────────────────────────────

    @app_commands.command(
        name        = "admin",
        description = "Open the admin control panel.",
    )
    @is_admin()
    @defer(ephemeral=True)
    async def admin(self, interaction: discord.Interaction) -> None:
        """
        Open the panel on its menu.

        A fresh view per invocation, never shared: it holds the section
        and the loaded player record, and two admins sharing one would
        each be navigating the other's panel.
        """
        LOG.info(
            "Admin %s (%s) opened the admin panel.",
            interaction.user.name,
            interaction.user.id,
        )
        view = AdminView(
            self._bot,
            interaction.user.id,
            window     = self._config.analytics_window,
            result_ttl = self._config.result_ttl,
        )
        await view.open(interaction)
