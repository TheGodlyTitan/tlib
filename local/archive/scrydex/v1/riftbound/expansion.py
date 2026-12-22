from __future__ import annotations
from datetime import date, datetime
from pydantic import field_validator, HttpUrl

from ..models import ScrydexModel

from .enums import Language, LanguageCode
 
 
__all__ = (
    "RiftboundExpansion",
)


class RiftboundExpansion(ScrydexModel):
    
    id: str
    name: str
    type: str
    code: str
    total: int
    printed_total: int
    release_date: date
    logo: HttpUrl 
    language: Language
    language_code: LanguageCode
    
    @field_validator("release_date", mode="before")
    @classmethod
    def parse_release_date(cls, value: object) -> object:
        if isinstance(value, str):
            return datetime.strptime(value, "%Y/%m/%d").date()
        return value