from __future__ import annotations

from discord import app_commands

from api.accounts import (
    AlreadyRegisteredError,
    RestoreRequiredError,
    AccountBannedError,
    NotRegisteredError,
)
from errors import iCollectException


__all__ = (
    "BotError",
    "IconError",
    "CheckFailure",
    "NotRegistered",
    "AlreadyRegistered",
    "RestoreRequired",
    "AccountBanned",
    "DrawFeatureDisabled",
    "ChallengeFailed",
    "NotAdminError",
    "TimezoneRefused",
)


# ── Base ──────────────────────────────────────────────────────────────────────

class BotError(iCollectException):
    """
    Base class for all Discord-bot-layer errors.
    """


class IconError(iCollectException):
    """
    Raised by `IconRegistry` when it cannot load or resolve its icons.
    """


class CheckFailure(BotError, app_commands.CheckFailure):
    """
    Base class for every refusal an app command check raises.

    Both bases carry their weight. `app_commands.CheckFailure` is what
    makes discord.py route the refusal as a failed check rather than as
    a command error, so a raise from a predicate reaches
    `cog_app_command_error` already classified and an unrecognised one
    falls through to discord.py's own handling. `BotError` is what
    makes it catchable as one of ours, so a caller that is not a
    command — a button callback, a view — can catch the domain error
    without importing a client exception to do it.

    Every refusal in this module is one of these. A check that raises
    anything else is a bug: discord.py would report it as a
    `CommandInvokeError` and the handler would log it as unexpected.
    """


# ── Account Status Refusals ───────────────────────────────────────────────────
#
# One per `AccountStatus`, each pairing the domain error with the
# `CheckFailure` base above. The domain classes live in
# `icollect.api.accounts.errors` and carry no client base, which is what
# lets the service layer be imported without discord.py installed.
#
# These are what a check predicate raises; `status_error` picks the right
# one. Nothing matches on them: `resolve_error_embed` matches the domain
# class each one inherits, so a service raising the plain error from a
# command body reaches the same embed.

class NotRegistered(NotRegisteredError, CheckFailure):
    """
    Raised by a check when the invoker has never registered.
    """


class AlreadyRegistered(AlreadyRegisteredError, CheckFailure):
    """
    Raised by a check when the invoker is already registered.
    """


class RestoreRequired(RestoreRequiredError, CheckFailure):
    """
    Raised by a check when the invoker's account is soft-deleted.
    """


class AccountBanned(AccountBannedError, CheckFailure):
    """
    Raised by a check when the invoker's Discord ID is banned.
    """


# ── Draw Refusals ─────────────────────────────────────────────────────────────
#
# Raised and handled only by the draw cog, so they sit on the client side
# of the split rather than in `icollect.api.draw`, which the
# draw service imports. `DrawPoolUnavailable` stays there instead: the
# roller raises it from inside a service call, so it arrives as a
# `CommandInvokeError` the cog unwraps either way.

class DrawFeatureDisabled(CheckFailure):
    """
    Raised when the draw feature is switched off in config.
    """


class ChallengeFailed(CheckFailure):
    """
    Raised when a player does not clear an anti-automation challenge.

    Covers both a wrong answer past the attempt limit and a challenge
    left to expire. The draw is refused, nothing is written, and the
    player's suspicion score is left as it was — a failed challenge is
    not itself proof of automation, so it neither penalises further nor
    clears.
    """


# ── Privilege Refusals ────────────────────────────────────────────────────────

class NotAdminError(CheckFailure):
    """
    Raised when a non-admin user attempts an admin-only command.

    Attributes
    ----------
    user_id : `int`
        The Discord ID of the user who attempted the command.
    """

    def __init__(self, user_id: int) -> None:
        self.user_id = user_id
        super().__init__(f"User (ID: {user_id}) is not an admin")


class TimezoneRefused(BotError):
    """
    Raised when a timezone modal submission is invalid.

    This happens when both the select and text input are filled,
    or when the text input contains an invalid IANA key.

    Attributes
    ----------
    reason : `str`
        A human-readable explanation of why the timezone was refused.
    """

    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(reason)
