"""
Error Handling
~~~~~~~~~~~~~~
The one handler every `cog_app_command_error` delegates to.

Ten cogs each carried the same twenty-five lines: unwrap the
`CommandInvokeError`, resolve an embed, stay quiet if a gate had
already answered, log and fall back if nothing matched, send. They now
all call `handle_command_error`, and the two whose send differs call
`resolve_response_embed` and send it their own way.

Once a cog defines `cog_app_command_error` at all, discord.py treats
every error from its commands as handled and never falls through to a
bot-level handler: `CommandTree.on_error` skips an error whenever
`command._has_any_error_handlers()` is true, regardless of what the
cog's handler did with it. So an unrecognised error has to be answered
here, or the interaction says "thinking..." forever.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
import logging

from discord import app_commands

from .embeds import (
    resolve_error_embed,
    UnexpectedErrorEmbed,
)
from .utils import respond

if TYPE_CHECKING:
    import discord
    from .icons import IconRegistry

    type User = discord.User | discord.Member


__all__ = (
    "resolve_response_embed",
    "handle_command_error",
)


LOG = logging.getLogger(__name__)


# ── Handling ──────────────────────────────────────────────────────────────────

async def handle_command_error(
    interaction: discord.Interaction,
    error:       Exception,
    icons:       IconRegistry,
    *,
    recipient: User | None = None,
) -> None:
    """
    Answer a failed invocation with the embed that explains it.

    Parameters
    ----------
    interaction : `discord.Interaction`
        The failed invocation.
    error : `Exception`
        The error raised, still wrapped if discord.py wrapped it.
    icons : `IconRegistry`
        The bot's icon registry.
    recipient : `User` | `None`
        The player a transfer was aimed at. Passed only by `/pay`.
    """
    embed = resolve_response_embed(
        interaction,
        error,
        icons,
        recipient = recipient,
    )

    if embed is not None:
        await respond(interaction, embed=embed)


def resolve_response_embed(
    interaction: discord.Interaction,
    error:       Exception,
    icons:       IconRegistry,
    *,
    recipient: User | None = None,
) -> discord.Embed | None:
    """
    Resolve the embed a failed invocation should be answered with.

    For a caller that does not send it the way `handle_command_error`
    does. None means send nothing at all, which is narrower than the
    resolver's own None: an error the resolver does not word is logged
    and answered generically here, and only an already-answered refusal
    comes back as None.

    Parameters
    ----------
    interaction : `discord.Interaction`
        The failed invocation, named in the log line for an error
        nothing claimed.
    error : `Exception`
        The error raised, still wrapped if discord.py wrapped it.
    icons : `IconRegistry`
        The bot's icon registry.
    recipient : `User` | `None`
        The player a transfer was aimed at. Passed only by `/pay`.

    Returns
    -------
    `discord.Embed` | `None`
        The embed to send, or None if the interaction has already been
        answered and must not be answered twice.
    """
    if isinstance(error, app_commands.CommandInvokeError):
        error = error.original

    user  = interaction.user
    embed = resolve_error_embed(
        error,
        icons,
        user,
        recipient = recipient,
    )

    if embed is not None:
        return embed

    if isinstance(error, app_commands.CheckFailure):
        # A gate refuses by answering the interaction itself and
        # returning False, which discord.py reports as a bare
        # CheckFailure. Answering again would put two messages on one
        # interaction. Account refusals are CheckFailure subclasses
        # too, which is why this runs after the resolver and not
        # before it.
        return None

    command = interaction.command
    LOG.exception(
        "Unexpected error in '%s' used by %s (%s)",
        command.name if command else "unknown",
        user.name,
        user.id,
        exc_info = error,
    )

    return UnexpectedErrorEmbed(icons)
