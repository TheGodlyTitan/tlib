from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "Zone",
)


class Zone(ScrydexEnum):
    """A zone a Gundam Card Game unit can be deployed in."""

    SPACE = "Space"
    EARTH = "Earth"
