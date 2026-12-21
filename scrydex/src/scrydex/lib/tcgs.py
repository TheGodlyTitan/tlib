"""The games the SDK covers, and their API path segments."""
from __future__ import annotations

from enum import StrEnum


__all__ = (
    "TCG",
)


class TCG(StrEnum):
    """Every game the SDK covers, named once.

    The value is the API's own path segment and the member name is the
    SDK's, with nothing translating between them;
    ``docs/api-endpoints.md`` records the segments. A game package, a
    schema file and a table prefix all read this definition.
    """

    POKEMON   = "pokemon"
    LORCANA   = "lorcana"
    RIFTBOUND = "riftbound"
    GUNDAM    = "gundam"
    ONE_PIECE = "onepiece"
    MTG       = "magicthegathering"

    @property
    def package(self) -> str:
        """Return the SDK package name for the game."""
        return self.name.lower()
