from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "Language",
)


class Language(ScrydexEnum):
    """A language the Disney Lorcana API serves cards in."""

    ENGLISH = "English"
