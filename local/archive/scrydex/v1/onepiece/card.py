from __future__ import annotations
from ..models import ScrydexModel


__all__ = (
    "OnePieceCard",
)


class OnePieceCard(ScrydexModel):
    
    id: str
    name: str
    number: str
    printed_number: str