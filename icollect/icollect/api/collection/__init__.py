"""
Collection
~~~~~~~~~~
What a player owns: one row per copy, carrying its tag, grade and
provenance, and grouped series to expansion to card above that.

Named for the thing rather than the picture
-------------------------------------------
`bot/cogs/binder/` draws this as a binder, which is the Discord
metaphor for it, and a website would draw the same collection
differently. Every other feature's name is already a domain noun that
survives the client being replaced; this one was not, so the service
answers what a player owns and the cog keeps the name the player sees.

Reads `icollect.database` and `icollect.api.content`, and gates on
`icollect.api.accounts`. No client import at all.
"""
from __future__ import annotations

from .types import (
    ExpansionHolding,
    SeriesHolding,
    CardHolding,
    CopyHolding,
)
from .holdings import CollectionHoldings
from .service import CollectionService


__version__ = "1.0.0"
__all__ = (
    "CollectionHoldings",
    "CollectionService",
    "ExpansionHolding",
    "SeriesHolding",
    "CardHolding",
    "CopyHolding",
)
