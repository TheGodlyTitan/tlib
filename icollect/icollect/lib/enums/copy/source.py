from __future__ import annotations
from enum import (
    StrEnum, 
    auto
)


class CopySource(StrEnum):
    """
    Describes how a card copy originally came to exist.

    Used exclusively by CardLineage and written once at copy
    creation. Values are stored as strings in the database for
    auditability and migration safety.

    Members
    -------
    DRAWN:
        Card was obtained by drawing a card.
    SWAPPED:
        Card was received from wonder swap.
    PURCHASED:
        Card was purchased from the shop.
    FORGED:
        Card was created by forging three instances of a lower variant.
    REWARDED:
        Card was granted as a reward for an achievement, event, or
        milestone.
    ADMIN:
        Card was manually granted by an administrator. Used for
        corrections, compensation, or special circumstances.
    """

    DRAWN     = auto()
    SWAPPED   = auto()
    PURCHASED = auto()
    FORGED    = auto()
    REWARDED  = auto()
    ADMIN     = auto()