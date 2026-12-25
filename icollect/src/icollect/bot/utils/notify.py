from __future__ import annotations
from typing import TYPE_CHECKING
import logging

from discord import HTTPException

from lib.enums import NotifyTarget

from .respond import respond

if TYPE_CHECKING:
    from discord import (
        Interaction,
        Embed,
    )


__all__ = (
    "notify",
)


LOG = logging.getLogger(__name__)


async def notify(
    interaction: Interaction,
    /, *,
    embed:  Embed,
    target: NotifyTarget,
) -> None:
    """
    Put one message where the player asked for it.

    `OFF` sends nothing. `CHANNEL` answers the interaction, which is
    an ephemeral message only the player sees. `DM` sends a direct
    message, and falls back to the channel when it cannot be
    delivered: the player chose DM over the answer they were already
    getting, so dropping the message would take away something they
    asked for rather than something they declined.

    That fallback is what separates this from the payment receipt,
    which drops a closed DM because its recipient never asked to be
    messaged at all.

    Parameters
    ----------
    interaction : `Interaction`
        The interaction the message belongs to, and the channel path's
        destination. Its user is the DM path's.
    embed : `Embed`
        What to send, whichever way it goes.
    target : `NotifyTarget`
        Where the player asked for it.
    """
    if target is NotifyTarget.OFF:
        return

    if target is NotifyTarget.DM:
        user = interaction.user
        try:
            await user.send(embed=embed)
            return
        except HTTPException:
            LOG.debug(
                "Could not DM %s (%s); answering on the interaction.",
                user.name,
                user.id,
            )

    await respond(interaction, embed=embed)
