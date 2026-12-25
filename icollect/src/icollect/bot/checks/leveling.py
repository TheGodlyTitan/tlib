from __future__ import annotations
from typing import TYPE_CHECKING
import logging

from discord import app_commands

from bot.utils import respond
from bot.embeds import FeatureLockedEmbed

if TYPE_CHECKING:
    from collections.abc import Callable
    from discord import Interaction
    from lib.enums import Unlock


__all__ = (
    "check_unlock",
    "requires_unlock",
)


LOG = logging.getLogger(__name__)


# ── Checks ────────────────────────────────────────────────────────────────────

async def check_unlock(
    interaction: Interaction,
    unlock:      Unlock,
    /,
) -> bool:
    """
    Refuse the invoker, with the reason, unless they hold `unlock`.

    Public for the reason `accounts.resolve_status` is: a button
    callback carries no check decorators, and a feature reachable from
    a profile button as well as from a command has to gate both or
    gate neither.

    Goes through `LevelingService.load` rather than reading the unlock
    rows directly, which makes the gate self-healing: a player who
    passed the level before the unlock existed is granted it here
    instead of being refused until they open `/level`. The session
    `get_service` opens commits, so that grant sticks.

    Answers the interaction itself and returns False rather than
    raising, matching `ExtensionGate`. discord.py then reports a plain
    `CheckFailure` from a command, which every cog's handler already
    treats as answered.

    Parameters
    ----------
    interaction : `Interaction`
        The interaction to check, and to refuse.
    unlock : `Unlock`
        The feature it is reaching for.

    Returns
    -------
    `bool`
        True when the invoker holds the unlock. False once they have
        been told they do not, so a caller returns without answering
        again.
    """
    bot    = interaction.client
    curve  = bot.app_config.api.leveling.unlocks
    user   = interaction.user

    async with bot.api.leveling() as service:
        progression = await service.load(user.id)

    if unlock in progression.unlocked:
        return True

    LOG.debug(
        "Refused %r for %s (%s) at level %d.",
        unlock.value,
        user.name,
        user.id,
        progression.level,
    )
    await respond(
        interaction,
        embed = FeatureLockedEmbed(
            bot.icons,
            unlock,
            required = curve[unlock],
            current  = progression.level,
        ),
    )
    return False


def requires_unlock[T](unlock: Unlock) -> Callable[[T], T]:
    """
    App command check requiring the invoker to hold one unlock.

    Must sit outside `is_registered`, so it runs after it: the gate
    reads the player's progression, and the reconcile inside that read
    has a foreign key an unregistered ID cannot satisfy. Checks run in
    the order they were appended, which is innermost first, so this
    decorator goes above the account one.

    Parameters
    ----------
    unlock : `Unlock`
        The feature the command belongs to.

    Returns
    -------
    `Callable[[T], T]`
        The decorator, as `app_commands.check` builds it.
    """
    async def predicate(interaction: Interaction) -> bool:
        return await check_unlock(interaction, unlock)

    return app_commands.check(predicate)
