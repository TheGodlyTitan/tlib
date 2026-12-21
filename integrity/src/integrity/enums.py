from __future__ import annotations
from enum import StrEnum


class IssueStatus(StrEnum):
    OPEN            = "open"
    CONFIRMED       = "confirmed"
    REPORTED        = "reported"
    ACKNOWLEDGED    = "acknowledged"
    RESOLVED        = "resolved"
    WONT_FIX        = "wont_fix"


class IssueSeverity(StrEnum):
    
    CRITICAL = "critical"
    """Major data corruption or widespread incorrect information."""
    
    HIGH = "high"
    """Significant incorrect or missing information affecting usability."""
    
    MEDIUM = "medium"
    """Noticeable inconsistency that affects some functionality."""
    
    LOW = "low"
    """Minor metadata or presentation issue."""
    
    INFO = "info"
    """Unexpected behavior worth recording but not necessarily an issue."""