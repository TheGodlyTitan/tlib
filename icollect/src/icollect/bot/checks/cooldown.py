from __future__ import annotations
from typing import TYPE_CHECKING

from discord.app_commands import Cooldown

if TYPE_CHECKING:
    from discord import Interaction
    from lib.types import PlayerID
    from bot.client import BotClient
    from api.draw import CooldownConfig
    from bot.cogs.draw.commands import DrawCommands


__all__ = (
    "COG_NAME",
    "draw_cooldown",
)


# The cog's registered name, as `app_commands.checks.dynamic_cooldown` has
# no way to reach the cog it is decorating — the factory is resolved at
# class-definition time, before any instance exists.
COG_NAME = "draw"


# One bucket per player, held here rather than left to
# `dynamic_cooldown`: it keeps a mapping of its own but closes over it,
# so a bucket it built cannot be read from outside, and the admin panel
# edits the rate a loaded bucket was built from.
#
# Nothing prunes this. A `Cooldown` is a handful of floats, and dropping
# one whose window is still open would hand the player a free draw;
# evict on fully elapsed windows if the player base ever makes the size
# worth the risk.
_BUCKETS: dict[PlayerID, Cooldown] = {}


# ── Factory ───────────────────────────────────────────────────────────────────

async def draw_cooldown(interaction: Interaction) -> Cooldown | None:
    """
    Build the draw cooldown from live config.

    Dynamic rather than a fixed `checks.cooldown(rate, per)` for two
    reasons: the rate comes from config, which a decorator would capture at
    import; and owners can bypass it, which needs the interaction.

    Parameters
    ----------
    interaction : `Interaction`
        The invocation being rate-limited.

    Returns
    -------
    `Cooldown` | `None`
        The cooldown to apply, or None for no limit at all — which is what
        `dynamic_cooldown` takes as "let this through". Returned for an
        owner with `owner_bypass` set, and also whenever the cog cannot be
        resolved: a missing cog means the extension is being torn down, and
        refusing every draw on the way out is worse than not rate-limiting
        the last few.
    """
    bot: BotClient = interaction.client  # type: ignore[assignment]
    cog: DrawCommands | None = bot.get_cog(COG_NAME)  # type: ignore[assignment]

    if cog is None:
        return None

    config = cog.cooldown_config

    if config.owner_bypass and await bot.is_owner(interaction.user):
        return None

    return _bucket(interaction.user.id, config)


def _bucket(player_id: PlayerID, config: CooldownConfig) -> Cooldown:
    """
    Return the player's draw bucket, building one if they have none.

    A bucket whose limits no longer match the config is replaced: the
    admin panel edits a loaded config at runtime, and a draw should be
    limited by the rate as it is now.

    Parameters
    ----------
    player_id : `PlayerID`
        The player being rate-limited.
    config : `CooldownConfig`
        The live cooldown settings.

    Returns
    -------
    `Cooldown`
        The bucket, held across calls so everything that draws for this
        player spends from the one allowance.
    """
    limits = (config.rate, config.per_seconds)
    bucket = _BUCKETS.get(player_id)

    if bucket is None or (bucket.rate, bucket.per) != limits:
        bucket = Cooldown(*limits)
        _BUCKETS[player_id] = bucket

    return bucket
