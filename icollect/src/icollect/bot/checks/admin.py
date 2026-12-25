from __future__ import annotations
from typing import TYPE_CHECKING
import logging

from discord import app_commands

from bot.errors import NotAdminError

if TYPE_CHECKING:
    from discord import Interaction
    from bot.client import BotClient


__all__ = (
    "is_admin",
)


LOG = logging.getLogger(__name__)


# ── Checks ────────────────────────────────────────────────────────────────────

def is_admin():
    """
    App command check restricting a command to the configured admin IDs.

    Raises rather than answering, unlike the extension and unlock
    gates: a non-admin reaching an admin command is worth a log line
    and a named refusal, and the admin cog's handler shows the embed
    for it.

    Raises
    ------
    `NotAdminError`
        If the invoking user's ID is not in the admin extension's
        configured `user_ids`.
    """
    async def predicate(interaction: Interaction) -> bool:
        bot: BotClient = interaction.client  # type: ignore[assignment]
        user = interaction.user

        if user.id not in bot.app_config.discord.admin.user_ids:
            raise NotAdminError(user.id)

        return True

    return app_commands.check(predicate)
