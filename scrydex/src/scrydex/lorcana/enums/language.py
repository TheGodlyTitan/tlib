from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "Language",
    "LanguageCode",
)


class Language(ScrydexEnum):
    """A language the Disney Lorcana API serves cards in."""

    ENGLISH = "English"


class LanguageCode(ScrydexEnum):
    """The API's two-letter code for a Disney Lorcana language."""

    ENGLISH = "EN"