from __future__ import annotations

from enum import (
    StrEnum, 
    auto
)

class Currency(StrEnum):
    """
    Identifies a currency in the game economy.

    Values are stored as lowercase slugs in the database
    and used as keys for emoji config mapping.

    Members
    -------
    COIN:
        Standard earnable currency. The primary economy currency —
        earned through draws, trades, and daily rewards.
    GOLD:
        Premium currency. Harder to obtain than coins —
        earned through milestones, special events, and achievements.
    SHINEDUST:
        Rare currency obtained from pulling non-default card variants
        such as Reverse Holo, Holofoil, and special prints.
    """

    COIN            = auto()
    GOLD            = auto()
    SHINEDUST       = auto()
    SHOP_TICKET     = auto()
    EVENT_TICKET    = auto()
    PREMIUM_TICKET  = auto()
    EMBLEM_TICKET   = auto()
    ADVANCED_TICKET = auto()
    SPECIAL_TICKET  = auto()
    
    @property
    def label(self) -> str:
        """Human-readable display label — e.g. SHOP_TICKET → 'Shop Ticket'."""
        return self.name.replace("_", " ").title()
    
