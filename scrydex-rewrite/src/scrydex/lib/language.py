from __future__ import annotations

from .enums import ScrydexEnum


__all__ = (
    "Language",
)


class Language(ScrydexEnum):
    """A language the API serves card text in, across every game."""

    ENGLISH             = "English"
    JAPANESE            = "Japanese"
    LATIN               = "Latin"
    KOREAN              = "Korean"
    SPANISH             = "Spanish"
    ANCIENT_GREEK       = "Ancient Greek"
    PHYREXIAN           = "Phyrexian"
    FRENCH              = "French"
    GERMAN              = "German"
    DWARVISH            = "Dwarvish"
    QUENYA              = "Quenya"
    CHINESE_SIMPLIFIED  = "Chinese Simplified"
    ITALIAN             = "Italian"
    PORTUGUESE_BRAZIL   = "Portuguese (Brazil)"
    RUSSIAN             = "Russian"
    SANSKRIT            = "Sanskrit"
    HEBREW              = "Hebrew"
    CHINESE_TRADITIONAL = "Chinese Traditional"
    ARABIC              = "Arabic"
