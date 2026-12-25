from __future__ import annotations
from typing import TYPE_CHECKING
import logging

from discord.ext import commands
from discord import app_commands
import discord

from bot.handler import handle_command_error
from bot.features import ExtensionGate
from bot.checks import (
    is_registered,
    defer,
)
from bot.ui import DailyView

if TYPE_CHECKING:
    from bot.client import BotClient
    from api.dailies import DailyBoard
    from lib.types import PlayerID
    from .config import DailiesCogConfig


__all__ = (
    "COG_NAME",
    "DailyCommands",
)


LOG = logging.getLogger(__name__)


# The cog's registered name. A constant rather than a literal at each
# call site, the way `grading.commands.COG_NAME` is, so a rename is one
# edit and the tests assert it.
COG_NAME = "dailies"


class DailyCommands(
    ExtensionGate,
    commands.Cog,
    name        = COG_NAME,
    description = "Claim a reward for turning up",
):
    """
    The command that opens a player's dailies board.

    Commands
    --------
    `/daily`

    Behind no unlock level
    ----------------------
    Every other extension with a gate earns it: grading is a thing to
    do with a collection, payments need somebody to pay. A daily
    reward is what gives a new player a reason to come back on day
    two, so gating it behind a level means the players it is for
    cannot reach it. `is_registered` and the extension switch are the
    only gates.

    One entry point, and it is the player's own
    -------------------------------------------
    No `user` parameter and no context menu. A board is a record of
    somebody's own attendance and the button on it pays whoever
    pressed, so there is nothing for a target to mean. The view
    carries the invoker's ID and never takes one.

    The service decides everything about a claim
    --------------------------------------------
    This cog reads one board and opens one view. Which day it is,
    whether the streak continues, what the claim pays and whether it
    has already been made are all `DailyService`'s, which is why there
    is nothing here between the command and the screen.
    """

    def __init__(
        self,
        bot:    BotClient,
        config: DailiesCogConfig,
    ) -> None:
        self._bot    = bot
        self._config = config

    # ── /daily ────────────────────────────────────────────────────────────────

    @app_commands.command(
        name        = "daily",
        description = "Claim your daily reward.",
    )
    @is_registered()
    @defer(ephemeral=True)
    async def daily(self, interaction: discord.Interaction) -> None:
        """
        Open your dailies board.
        """
        user  = interaction.user
        board = await self._load(user.id)

        LOG.debug(
            "User %s (%s) opened dailies: streak=%d claimed_today=%s.",
            user.name,
            user.id,
            board.streak,
            board.claimed_today,
        )

        view = DailyView(
            user.id,
            self._bot.icons,
            self._bot.api.dailies,
            board,
        )
        await view.open(interaction)

    # ── Loading ───────────────────────────────────────────────────────────────

    async def _load(self, player_id: PlayerID) -> DailyBoard:
        """
        Read one player's board over its own session.

        Parameters
        ----------
        player_id : `PlayerID`
            The Discord ID to read.

        Returns
        -------
        `DailyBoard`
            Their board, claimed or not.
        """
        async with self._bot.api.dailies() as service:
            return await service.load(player_id)

    # ── Error Handling ────────────────────────────────────────────────────────

    async def cog_app_command_error(
        self,
        interaction: discord.Interaction,
        error:       app_commands.AppCommandError,
    ) -> None:
        """
        Answer a failed invocation with the embed that explains it.

        `bot.handler` carries the rest of it, including why an error
        this cog does not recognise still has to be answered here.
        """
        await handle_command_error(interaction, error, self._bot.icons)
