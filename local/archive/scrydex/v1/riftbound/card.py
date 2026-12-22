from __future__ import annotations
from pydantic import Field

from ..models import Image, ScrydexModel

from .enums import (
    Domain,
    CardType,
    Rarity
)


class RiftboundCard(ScrydexModel):
    
    id: str
    name: str
    number: str
    printed_number: str
    domain: Domain
    type: CardType
    artist: str
    rarity: Rarity
    rules: list[str] = Field(default_factory=list)
    images: list[Image] = Field(default_factory=list)
    

    

    
    
    
    
    
    