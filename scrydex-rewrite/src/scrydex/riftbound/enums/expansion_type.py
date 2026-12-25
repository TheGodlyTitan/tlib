from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "ExpansionType",
)


class ExpansionType(ScrydexEnum):
    """What kind of release a Riftbound expansion is."""

    MAIN    = "Main"
    STARTER = "Starter"