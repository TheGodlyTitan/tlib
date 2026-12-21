from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "Language",
    "LanguageCode",
)


class Language(ScrydexEnum):
    """A language the Pokemon TCG API serves cards in."""

    ENGLISH  = "English"
    JAPANESE = "Japanese"

    def to_code(self) -> LanguageCode:
        """Return the two-letter code for this language."""
        return LanguageCode[self.name]


class LanguageCode(ScrydexEnum):
    """The API's two-letter code for a Pokemon TCG language."""

    ENGLISH  = "EN"
    JAPANESE = "JA"

    def to_language(self) -> Language:
        """Return the language this code stands for."""
        return Language[self.name]