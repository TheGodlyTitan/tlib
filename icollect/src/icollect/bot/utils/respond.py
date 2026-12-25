from __future__ import annotations
from typing import TYPE_CHECKING
import logging

from discord import NotFound

if TYPE_CHECKING:
    from discord import (
        Interaction,
        Embed,
        File,
        ui,
    )


__all__ = (
    "respond",
)


LOG = logging.getLogger(__name__)


async def respond(
    interaction: Interaction,
    /, *,
    embed:        Embed | None   = None,
    content:      str | None     = None,
    file:         File | None    = None,
    view:         ui.View | None = None,
    ephemeral:    bool           = True,
    delete_after: float | None   = None,
) -> None:
    """
    Answer an interaction without caring whether it was deferred.

    Every response path in this bot previously assumed `followup.send`,
    which is only valid once the interaction has been deferred or
    replied to. Checks and cog `interaction_check`s run *before*
    `@defer` — discord.py evaluates `Cog.interaction_check` ahead of a
    command's own checks — so an error raised there reached a followup
    on an interaction Discord had never been told about, and the message
    was silently dropped.

    This picks the correct call from the interaction's own state, so a
    caller can report a refusal from anywhere in the lifecycle.

    Parameters
    ----------
    interaction : `Interaction`
        The interaction to answer.
    embed : `Embed` | `None`
        Embed to send, if any.
    content : `str` | `None`
        Message content to send, if any.
    file : `File` | `None`
        Attachment to send, if any.
    view : `ui.View` | `None`
        Components to attach, if any. Omitted rather than passed as
        None when absent, because discord.py treats an explicit None
        as "clear the components" on some paths and as the default on
        others.
    ephemeral : `bool`
        Whether the reply is private to the invoker. Defaults to True.
    delete_after : `float` | `None`
        Seconds to leave the message on screen, if it should not stay.
        `send_message` takes this itself; `Webhook.send` does not, so
        the followup path deletes the message it gets back instead.
    """
    kwargs = {"ephemeral": ephemeral}
    if embed is not None:
        kwargs["embed"] = embed
    if content is not None:
        kwargs["content"] = content
    if file is not None:
        kwargs["file"] = file
    if view is not None:
        kwargs["view"] = view

    try:
        if interaction.response.is_done():
            message = await interaction.followup.send(**kwargs)
            if delete_after is not None and message is not None:
                await message.delete(delay = delete_after)
        else:
            if delete_after is not None:
                kwargs["delete_after"] = delete_after
            await interaction.response.send_message(**kwargs)
    except NotFound:
        # The interaction token expired, or the user dismissed the
        # ephemeral message. Nothing to answer and nothing to report.
        LOG.debug("Interaction gone before a response could be sent.")
