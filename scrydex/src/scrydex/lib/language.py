from __future__ import annotations

from .enums import ScrydexEnum


__all__ = (
    "Language",
    "LanguageCode",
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


class LanguageCode(ScrydexEnum):
    """The API's code for a language across all games."""

    ENGLISH             = "EN"
    JAPANESE            = "JA"
    LATIN               = "LA"
    KOREAN              = "KO"
    SPANISH             = "ES"
    ANCIENT_GREEK       = "GRC"
    PHYREXIAN           = "PX"
    FRENCH              = "FR"
    GERMAN              = "DE"
    DWARVISH            = "DW"
    QUENYA              = "QYA"
    CHINESE_SIMPLIFIED  = "ZH-CN"
    ITALIAN             = "IT"
    PORTUGUESE_BRAZIL   = "PT"
    RUSSIAN             = "RU"
    SANSKRIT            = "SA"
    HEBREW              = "IW"
    CHINESE_TRADITIONAL = "ZH-TW"
    ARABIC              = "AR"
