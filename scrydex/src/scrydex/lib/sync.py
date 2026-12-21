from __future__ import annotations
from typing import NamedTuple


__all__ = (
    "SyncResult",
)


class SyncResult(NamedTuple):
    """Count rows written by one catalogue sync, by resource.

    Attributes
    ----------
    cards : `int`
        How many card rows were written.
    expansions : `int`
        How many expansion rows were written.
    products : `int`
        How many sealed product rows were written. `0` for games
        without sealed products.
    """

    cards:      int
    expansions: int
    products:   int
