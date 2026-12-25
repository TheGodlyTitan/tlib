from __future__ import annotations
from typing import TYPE_CHECKING
import logging

from discord import (
    app_commands,
    Interaction,
)

from bot.errors import (
    AlreadyRegistered,
    RestoreRequired,
    AccountBanned,
    NotRegistered,
)
from api.accounts import (
    AccountService,
    AccountStatus,
    status_cache,
    StatusCache,
)

if TYPE_CHECKING:
    from lib.types import PlayerID
    from bot.client import BotClient


__all__ = (
    "resolve_status",
    "status_error",
    "is_registered",
    "has_status",
)


LOG = logging.getLogger(__name__)


# ── Resolution ────────────────────────────────────────────────────────────────

async def resolve_status(
    bot:       BotClient,
    player_id: PlayerID,
    /, *,
    cache:     StatusCache | None = None,
) -> AccountStatus:
    """
    Resolve a player's account status, without a database round trip
    where the cache can answer.

    The cache is consulted *before* a session is opened rather than inside
    the service, which is the whole point: `bot.get_service` opens a
    session and commits it on exit, so a check that reached the service
    first would pay for a connection even on a hit. This is the hot
    path: it runs ahead of essentially every command in every extension.

    Exposed rather than private because other extensions gate on account
    status too, and should share this path rather than opening their own
    session to ask the same question.

    Parameters
    ----------
    bot : `BotClient`
        The bot, for its session factory and shared cache.
    player_id : `PlayerID`
        The Discord user ID to resolve.
    cache : `StatusCache` | `None`
        Cache to use. None resolves the cache `icollect.api.accounts`
        shares, which is what every real caller wants; tests pass their
        own.

    Returns
    -------
    `AccountStatus`
        The resolved status.
    """
    cache = cache if cache is not None else status_cache()

    cached = cache.get(player_id)
    if cached is not None:
        return cached

    async with bot.get_service(AccountService, cache=cache) as service:
        return await service.get_status(player_id)


async def _invoker_status(interaction: Interaction) -> AccountStatus:
    """
    Resolve the invoking user's account status.

    Parameters
    ----------
    interaction : `Interaction`
        The interaction being checked.

    Returns
    -------
    `AccountStatus`
        The invoker's status.
    """
    bot: BotClient = interaction.client # type: ignore[assignment]
    return await resolve_status(bot, interaction.user.id)


async def status_error(
    interaction: Interaction,
    status:      AccountStatus,
) -> Exception:
    """
    Return the error reporting why a status failed a check.

    Public for the same reason `resolve_status` is: an entry point that
    is not a command cannot use a check decorator, and a button
    callback refusing an unregistered player should raise the error
    every other refusal raises rather than inventing its own. Returned
    unraised so a caller can hand it straight to `resolve_error_embed`.

    Async only for the ban case, which reads the reason so
    `AccountBannedEmbed` can show the player *why* rather than only that
    they are barred. That is one extra query on a path that only runs when
    a banned player is being refused, which is rare and already a
    dead-ended interaction. The ordinary refusals cost nothing.

    Parameters
    ----------
    interaction : `Interaction`
        The interaction being refused, for the invoker and the bot.
    status : `AccountStatus`
        The status that failed the check.

    Returns
    -------
    `Exception`
        The matching `icollect.bot.errors` refusal, unraised. Each
        one is both its domain error and a `CheckFailure`, so a
        predicate can raise it and `resolve_error_embed` can match
        it.
    """
    player_id = interaction.user.id

    match status:
        case AccountStatus.BANNED:
            return AccountBanned(
                player_id, await _ban_reason(interaction, player_id)
            )
        case AccountStatus.ACTIVE:
            return AlreadyRegistered(player_id)
        case AccountStatus.DELETED:
            return RestoreRequired(player_id)
        case _:
            return NotRegistered(player_id)


async def _ban_reason(
    interaction: Interaction,
    player_id:   PlayerID,
) -> str | None:
    """
    Read why a player is banned, for the embed that tells them.

    Never raises: a refusal that cannot load its reason should still be a
    refusal, so a failed lookup degrades to None and the embed drops its
    reason block rather than the check itself blowing up into a generic
    internal error.

    Parameters
    ----------
    interaction : `Interaction`
        The interaction being refused, for its bot.
    player_id : `PlayerID`
        The banned Discord ID.

    Returns
    -------
    `str` | `None`
        The ban reason, or None if it could not be read.
    """
    bot: BotClient = interaction.client  # type: ignore[assignment]

    try:
        async with bot.api.accounts() as service:
            ban = await service.get_ban(player_id)
    except Exception:
        LOG.exception(
            "Could not read the ban reason for player %s.", player_id
        )
        return None

    return ban.reason if ban is not None else None


# ── Checks ────────────────────────────────────────────────────────────────────

def is_registered():
    """
    App command check requiring the invoking user to have an ACTIVE
    account.

    The check every gameplay command wants. Raises `AccountBanned` for
    a banned ID, `RestoreRequired` if their account is soft-deleted, or
    `NotRegistered` if they have never registered, so the refusal says
    which of the three it was and the cog can show the matching embed.
    """
    async def predicate(interaction: Interaction) -> bool:
        status = await _invoker_status(interaction)

        if status is AccountStatus.ACTIVE:
            return True

        raise await status_error(interaction, status)

    return app_commands.check(predicate)


def has_status(*allowed: AccountStatus):
    """
    App command check requiring the invoking user's account status to be
    one of `allowed`.

    What the lifecycle commands need, where the acceptable state is not
    ACTIVE: `/start` wants NONE or DELETED, `/restore` wants DELETED. A
    status outside the allowed set raises the error that names it, so the
    refusal tells the player what state they are actually in rather than
    what state was wanted.

    BANNED is never implicitly allowed. Passing it explicitly is possible
    and means what it says, but no lifecycle command does: a banned ID is
    refused by every one of them.

    Parameters
    ----------
    *allowed : `AccountStatus`
        One or more statuses that should pass the check.

    Raises
    ------
    `AccountStatusError`
        The subclass corresponding to the invoker's actual status.
    """
    async def predicate(interaction: Interaction) -> bool:
        status = await _invoker_status(interaction)

        if status in allowed:
            return True

        raise await status_error(interaction, status)

    return app_commands.check(predicate)
