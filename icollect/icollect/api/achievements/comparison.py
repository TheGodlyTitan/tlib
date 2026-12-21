from __future__ import annotations
from typing import TYPE_CHECKING
from enum import StrEnum, auto

if TYPE_CHECKING: 
    from typing import Iterable


__all__ = (
    "CountComparison",
    "MatchComparison",
)


class CountComparison(StrEnum):
    
    GT  = auto()
    GTE = auto()
    EQ  = auto()
    LT  = auto()
    LTE = auto()

    def compare(self, actual: int, target: int) -> bool:
        match self:
            case self.GT:
                return actual > target
            case self.GTE:
                return actual >= target
            case self.EQ:
                return actual == target
            case self.LT:
                return actual < target
            case self.LTE:
                return actual <= target

      
class MatchComparison(StrEnum):
    
    ALL = auto()
    ANY = auto()

    def compare(self, results: Iterable[bool]) -> bool:
        match self:
            case self.ALL:
                return all(results)
            case self.ANY:
                return any(results)