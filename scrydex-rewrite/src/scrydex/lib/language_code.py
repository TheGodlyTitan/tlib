from __future__ import annotations

from .enums import ScrydexEnum


__all__ = (
    "LanguageCode",
)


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
