from __future__ import annotations

from .status import AccountStatus


__all__ = (
    "AccountError",
    "RegistrationClosedError",
    "DeletionClosedError",
    "RestorationClosedError",
    "AccountStatusError",
    "NotRegisteredError",
    "AlreadyRegisteredError",
    "RestoreRequiredError",
    "AccountBannedError",
)


# ── Base ──────────────────────────────────────────────────────────────────────

class AccountError(Exception):
    """Base class for all account-related errors."""


# ── Availability ──────────────────────────────────────────────────────────────
#
# Raised when the action itself is switched off in config, regardless of
# who asked. Not `CheckFailure` subclasses: the command body raises these
# after its checks have already passed, so they arrive as a
# `CommandInvokeError` for the cog handler to unwrap.

class RegistrationClosedError(AccountError):
    """Raised when registration is closed."""
    def __init__(self) -> None:
        super().__init__("Registration is currently closed")


class DeletionClosedError(AccountError):
    """Raised when account deletion is disabled."""
    def __init__(self) -> None:
        super().__init__("Account deletion is currently disabled")


class RestorationClosedError(AccountError):
    """Raised when account restoration is disabled."""
    def __init__(self) -> None:
        super().__init__("Account restoration is currently disabled")


# ── Status ────────────────────────────────────────────────────────────────────

class AccountStatusError(AccountError):
    """
    Base class for errors raised when a player's account status doesn't
    match what an action requires.

    Each subclass corresponds to exactly one `AccountStatus` value. A
    new status needs a new subclass here, or `resolve_error_embed`
    falls through to its generic case. A check predicate raises the
    `icollect.bot.errors` subclass instead, which adds the discord.py
    base this package cannot import.

    Attributes
    ----------
    player_id : `int`
        The player the check was run against.
    status : `AccountStatus`
        The status this error reports, set by each subclass.
    """

    status: AccountStatus  # set by each subclass

    def __init__(self, player_id: int, message: str) -> None:
        self.player_id = player_id
        super().__init__(message)


class NotRegisteredError(AccountStatusError):
    """Raised when an action requires registration and finds none."""
    status = AccountStatus.NONE

    def __init__(self, player_id: int) -> None:
        super().__init__(
            player_id,
            f"Player (ID: {player_id}) is not a registered player",
        )


class AlreadyRegisteredError(AccountStatusError):
    """Raised when an already-registered player registers again."""
    status = AccountStatus.ACTIVE

    def __init__(self, player_id: int) -> None:
        super().__init__(
            player_id,
            f"Player (ID: {player_id}) is already registered",
        )


class RestoreRequiredError(AccountStatusError):
    """
    Raised when an action needs an active account and finds a
    soft-deleted one, which must be restored first.
    """
    status = AccountStatus.DELETED

    def __init__(self, player_id: int) -> None:
        super().__init__(
            player_id,
            f"Player (ID: {player_id}) must restore their account first",
        )


class AccountBannedError(AccountStatusError):
    """
    Raised when a banned Discord ID attempts any account action.

    Attributes
    ----------
    reason : `str` | `None`
        Why the ID was banned, where the raiser knew it. `None`
        means the reason was not loaded, never that none was given.
    """
    status = AccountStatus.BANNED

    def __init__(self, player_id: int, reason: str | None = None) -> None:
        self.reason = reason
        super().__init__(
            player_id,
            f"Player (ID: {player_id}) is banned from using the bot",
        )
