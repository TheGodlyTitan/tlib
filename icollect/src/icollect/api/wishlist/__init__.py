"""
Wishlist
~~~~~~~~
The cards a player wants, and the cap on how many they may want at
once.

Reads `icollect.database` and `icollect.api.content`, and gates on
`icollect.api.accounts`. No client import at all.
"""
from __future__ import annotations

from .errors import *
from .types   import WishlistSnapshot
from .service import WishlistService


__version__ = "1.0.0"
from .config import WishlistAPIConfig


__all__ = (
    "WishlistAPIConfig",
    "WishlistSnapshot",
    "WishlistService",
    "WishlistError",
    "WishlistFullError",
)
