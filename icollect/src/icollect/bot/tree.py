from __future__ import annotations
from typing import TYPE_CHECKING

from discord import app_commands

if TYPE_CHECKING:
    from discord import Interaction


__all__ = (
    "ICollectTree",
)


class ICollectTree(app_commands.CommandTree):
    """
    The bot's command tree, wired so unhandled errors reach the client.

    `BotClient.on_app_command_error` reads like a discord.py event, but
    the library has no such event — nothing dispatched it, so the bot's
    last-resort handler and its `UnexpectedErrorEmbed` were unreachable and
    an unexpected failure left the user with a spinner and nothing else.
    `CommandTree.on_error` is the real hook, and this forwards it on.

    The early return matches the library's own default: a command whose
    cog already has an error handler has been dealt with, and answering
    again here would put two messages on one interaction.
    """

    async def on_error(
        self,
        interaction: Interaction,
        error:       app_commands.AppCommandError,
        /,
    ) -> None:
        """
        Forward an unhandled command error to the client.

        Parameters
        ----------
        interaction : `Interaction`
            The interaction the failed command was invoked through.
        error : `app_commands.AppCommandError`
            The error that was raised.
        """
        command = interaction.command

        if command is not None and command._has_any_error_handlers():
            return

        await self.client.on_app_command_error(interaction, error)
