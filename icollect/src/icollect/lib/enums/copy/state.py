from __future__ import annotations
from enum import (
    StrEnum, 
    auto
)


class CopyState(StrEnum):
    """
    Represents the current lifecycle state of a card copy.

    Controls which actions are permitted at any given time. A card in any
    non-AVAILABLE state is considered unavailable for most actions until
    returned to inventory.

    Members
    -------
    AVAILABLE :
        In the player's inventory, free for any action.
    TRADING :
        Committed to an active trade offer.
    LISTED :
        Listed on the market or auction house.
    GRADING :
        Submitted for condition grading.
    SHOWCASED :
        On display in a player's showcase.
    """

    AVAILABLE = auto()
    TRADING   = auto()
    LISTED    = auto()
    GRADING   = auto()
    SHOWCASED = auto()

    # ── Constructors ──────────────────────────────────────────────────────────
    
    @classmethod
    def initial(cls) -> CopyState:
        """Return the initial state for a newly created card copy."""
        return cls.AVAILABLE

    # ── Checks ────────────────────────────────────────────────────────────────
    
    @property
    def is_available(self) -> bool:
        """Return True if the copy is in inventory and free for any action."""
        return self == self.AVAILABLE

    @property
    def is_trading(self) -> bool:
        """Return True if the copy is committed to an active trade."""
        return self == self.TRADING

    @property
    def is_listed(self) -> bool:
        """Return True if the copy is listed on the market or auction house."""
        return self == self.LISTED

    @property
    def is_grading(self) -> bool:
        """Return True if the copy has been submitted for grading."""
        return self == self.GRADING

    @property
    def is_showcased(self) -> bool:
        """Return True if the copy is on display in a showcase."""
        return self == self.SHOWCASED

    @property
    def is_actionable(self) -> bool:
        """Return True if the copy can be acted on by the player."""
        return self in (self.AVAILABLE, self.SHOWCASED)