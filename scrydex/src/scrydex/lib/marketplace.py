from __future__ import annotations

from .enums import ScrydexEnum


__all__ = (
    "Marketplace",
)


class Marketplace(ScrydexEnum):
    """A marketplace the API quotes prices from."""

    TCG_PLAYER = "tcgplayer"
