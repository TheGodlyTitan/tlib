"""
Feature Embeds
~~~~~~~~~~~~~~
The two refusals about a feature's availability rather than a player's
request. One says the feature is off for everybody; the other says it is
on and the player has not levelled into it yet.

Both are their own classes rather than `ErrorEmbed` subclasses because
both name the feature they are refusing, and the feature is only known
at the call site.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from discord import (
    Embed,
    Color,
    utils,
)

if TYPE_CHECKING:
    from bot.icons import IconRegistry
    from lib.enums import Unlock


__all__ = (
    "FeatureDisabledEmbed",
    "FeatureLockedEmbed",
)


class FeatureDisabledEmbed(Embed):
    """
    Refuses a command in a cog that is switched off in its config.

    Parameters
    ----------
    icons : `IconRegistry`
        The bot's icon registry, for the lock glyph.
    feature_name : `str`
        The feature being refused, as it is named to the player.
    """

    def __init__(
        self,
        icons:        IconRegistry,
        feature_name: str,
    ) -> None:
        lock = icons.get_ui("lock")

        description = (
            f"**```{feature_name} Closed```**\n"
            f"> {lock}  {feature_name} is currently unavailable.\n\n"
            "> -# Please check back later!"
        )

        super().__init__(
            description = description,
            color       = Color.orange(),
            timestamp   = utils.utcnow(),
        )


class FeatureLockedEmbed(Embed):
    """
    Refuses a feature the player has not levelled into yet.

    Deliberately not `FeatureDisabledEmbed`. That one says the feature
    is off for everybody; this one says it is on and the player is not
    there yet. Told "unavailable" about something their next few levels
    will hand them, a player stops asking for the wrong reason.

    An unlock with no level in `leveling.yml` is reachable by nobody, so
    the line naming the level is dropped rather than quoting a
    requirement no amount of XP meets.

    Parameters
    ----------
    icons : `IconRegistry`
        The bot's icon registry, for the lock glyph.
    unlock : `Unlock`
        The feature being refused.
    required : `int` | `None`
        The level it arrives at, or None while nobody can reach it.
    current : `int`
        The level the player is on now.
    """

    def __init__(
        self,
        icons:    IconRegistry,
        unlock:   Unlock,
        *,
        required: int | None,
        current:  int,
    ) -> None:
        lock  = icons.get_ui("lock")
        label = unlock.label

        description = (
            f"**```{label} Locked```**\n"
            f"> {lock}  **{label}** is not yours yet."
        )

        if required is not None:
            description += (
                f"\n> -# Unlocks at level `{required}`."
                f" You are on level `{current}`."
            )

        super().__init__(
            description = description,
            color       = Color.orange(),
            timestamp   = utils.utcnow(),
        )
