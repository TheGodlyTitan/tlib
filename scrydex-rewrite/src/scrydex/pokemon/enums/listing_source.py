from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "ListingSource",
)


class ListingSource(ScrydexEnum):
    """The marketplace a Pokemon TCG listing came from."""

    EBAY     = "ebay"
    FANATICS = "fanatics"
    ALT      = "alt"