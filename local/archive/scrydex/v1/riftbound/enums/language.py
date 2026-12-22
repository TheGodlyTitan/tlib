from __future__ import annotations
from enum import StrEnum


__all__ = (
    "Language",
    "LanguageCode",
)


class Language(StrEnum):
    
    ENGLISH = "English"


class LanguageCode(StrEnum):
    
    ENGLISH = "EN"