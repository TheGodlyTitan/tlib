from __future__ import annotations

from enum import (
    StrEnum,
    auto,
)


__all__ = (
    "AccountStatus",
)


class AccountStatus(StrEnum):
    """
    A player's account state — the single value every account gate turns
    on.

    The four members are mutually exclusive readings of one Discord ID,
    resolved by `AccountService.get_status`.

    Members
    -------
    `NONE`
      The ID has never registered.
    `ACTIVE`
      Registered, not deleted, not banned — the only state that plays.
    `DELETED`
      Soft-deleted and restorable.
    `BANNED`
      Barred from the bot, whatever the account behind the ID, including
      when there is no player row at all.
    """

    NONE    = auto()
    ACTIVE  = auto()
    DELETED = auto()
    BANNED  = auto()

    # ── Display ───────────────────────────────────────────────────────────────

    @property
    def label(self) -> str:
        """Human-readable display label — e.g. DELETED → 'Deleted'."""
        return self.name.replace("_", " ").title()

    # ── Predicates ────────────────────────────────────────────────────────────

    @property
    def is_registered(self) -> bool:
        """
        Whether a player row exists for this ID, deleted or not.

        True for ACTIVE and DELETED. False for BANNED, which says
        nothing either way about the player row — ask the repository if
        that distinction matters.
        """
        return self in (AccountStatus.ACTIVE, AccountStatus.DELETED)

    @property
    def can_play(self) -> bool:
        """Whether this status may take game actions at all."""
        return self is AccountStatus.ACTIVE
