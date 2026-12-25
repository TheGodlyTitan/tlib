from __future__ import annotations

from enum import StrEnum, auto


__all__ = (
    "PlayerAction",
)


class PlayerAction(StrEnum):
    """
    The moderation actions the inspector can take on one player.

    One enum behind one select, rather than a button each. The row of
    buttons it replaces reflowed as a player's status changed, so the
    position of Delete depended on whether the account was banned; a
    select option carries its own label and keeps navigation to the
    buttons.

    Members
    -------
    BAN : `PlayerAction`
        Record a ban, or revise an existing one's reason.
    UNBAN : `PlayerAction`
        Lift a ban.
    DELETE : `PlayerAction`
        Delete the account, soft or permanently, behind a confirmation.
    RESTORE : `PlayerAction`
        Restore a soft-deleted account.
    BALANCE : `PlayerAction`
        Credit or debit one currency.
    XP : `PlayerAction`
        Set total XP.
    PITY : `PlayerAction`
        Reset the pity streak.
    """

    BAN     = auto()
    UNBAN   = auto()
    DELETE  = auto()
    RESTORE = auto()
    BALANCE = auto()
    XP      = auto()
    PITY    = auto()

    # ── Display ───────────────────────────────────────────────────────────────

    @property
    def label(self) -> str:
        """Short display name, for the select option."""
        return {
            PlayerAction.BAN:     "Ban",
            PlayerAction.UNBAN:   "Unban",
            PlayerAction.DELETE:  "Delete",
            PlayerAction.RESTORE: "Restore",
            PlayerAction.BALANCE: "Adjust Balance",
            PlayerAction.XP:      "Set XP",
            PlayerAction.PITY:    "Reset Pity",
        }[self]

    @property
    def summary(self) -> str:
        """One-line description, for the select option subtitle."""
        return {
            PlayerAction.BAN:     "Record a ban with a reason",
            PlayerAction.UNBAN:   "Lift the ban on this ID",
            PlayerAction.DELETE:  "Delete the account, behind a confirmation",
            PlayerAction.RESTORE: "Bring a soft-deleted account back",
            PlayerAction.BALANCE: "Credit or debit one currency",
            PlayerAction.XP:      "Set total XP to an exact figure",
            PlayerAction.PITY:    "Set the pity counter back to zero",
        }[self]

    @property
    def icon(self) -> str:
        """UI icon key for this action."""
        return {
            PlayerAction.BAN:     "shield_ban",
            PlayerAction.UNBAN:   "user_lock",
            PlayerAction.DELETE:  "trash",
            PlayerAction.RESTORE: "rotate_ccw",
            PlayerAction.BALANCE: "wallet",
            PlayerAction.XP:      "circle_star",
            PlayerAction.PITY:    "star_yellow",
        }[self]
