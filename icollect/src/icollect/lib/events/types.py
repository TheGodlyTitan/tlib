from __future__ import annotations
from typing import TYPE_CHECKING
from abc import ABC
from dataclasses import dataclass, field
from datetime import datetime, UTC

if TYPE_CHECKING:
    from ..enums import (
        CopyGrade,
    )
    from ..types import (
        PlayerID,
        PrintID
    )


__all__ = (
    "Event",
)


@dataclass(frozen=True, kw_only=True)
class Event(ABC):
    occurred_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    
@dataclass(frozen=True, kw_only=True)
class RandomDrawEvent(Event):
    player_id: PlayerID
    print_id: PrintID
    
@dataclass(frozen=True, kw_only=True)
class CardGradedEvent(Event):
    player_id: PlayerID
    print_id: PrintID
    grade: CopyGrade