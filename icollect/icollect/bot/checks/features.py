from __future__ import annotations
from typing import TYPE_CHECKING
import logging

from discord import app_commands

from bot.features import (
    extension_enabled,
    extension_name,
)
from bot.embeds import FeatureDisabledEmbed
from bot.utils import respond

if TYPE_CHECKING:
    from discord import Interaction


__all__ = (
    "requires_extension",
)


LOG = logging.getLogger(__name__)


# ── Checks ────────────────────────────────────────────────────────────────────

def requires_extension(module: str, /):
    """
    App command check refusing while the caller's extension is off.

    `ExtensionGate` already does this for every command in a cog, and a
    context menu is the one entry point it cannot reach:
    `ContextMenu._check_can_run` consults only the menu's own `checks`
    list and the menu has no cog binding, so a menu added to the tree
    would keep answering while the extension was switched off. This is
    that gate, in the only form a context menu accepts.

    The module path is passed in rather than read off the predicate,
    because `extension_name` resolves the name from where the caller
    lives and a check hoisted into `icollect/bot/` would resolve to
    its own location. Every call site passes `__name__`.

    Answers the interaction itself and returns False rather than
    raising, matching `ExtensionGate`: discord.py then raises a plain
    `CheckFailure`, which the cog's handler recognises as already
    answered.

    Parameters
    ----------
    module : `str`
        A dotted module path inside the extension being gated,
        normally the call site's `__name__`.
    """
    name = extension_name(module)

    async def predicate(interaction: Interaction) -> bool:
        bot = interaction.client

        if extension_enabled(bot.app_config, name):
            return True

        user = interaction.user
        LOG.debug(
            "Refused the %s menu for %s (%s) - extension disabled.",
            name,
            user.name,
            user.id,
        )
        await respond(
            interaction,
            embed = FeatureDisabledEmbed(bot.icons, name.title()),
        )
        return False

    return app_commands.check(predicate)
