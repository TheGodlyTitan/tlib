from __future__ import annotations
from enum import (
    StrEnum, 
    auto
)


class ExpansionType(StrEnum):
    """
    Represents the type of expansion.

    Values are stored as lowercase slugs in the database.
    Use the `label` property for human-readable display strings.

    Members
    -------
    REGULAR: Standard expansions.
    SPECIAL: Special or limited release expansions.
    ENERGY:  Energy only release expansions.
    PROMO:   Promotional card release expansions.
    """

    # ── Members ───────────────────────────────────────────────────────────────
    
    REGULAR = auto()
    SPECIAL = auto()
    ENERGY  = auto()
    PROMO   = auto()

    # ── Display ───────────────────────────────────────────────────────────────
    
    @property
    def label(self) -> str:
        """Human-readable display label."""
        return self.name.capitalize()
        
    # ── Checks ────────────────────────────────────────────────────────────────
    
    @property
    def is_regular(self) -> bool:
        return self is ExpansionType.REGULAR

    @property
    def is_special(self) -> bool:
        return self is ExpansionType.SPECIAL

    @property
    def is_energy(self) -> bool:
        return self is ExpansionType.ENERGY

    @property
    def is_promo(self) -> bool:
        return self is ExpansionType.PROMO

    @property
    def is_misc(self) -> bool:
        return self.is_promo or self.is_energy
        
    