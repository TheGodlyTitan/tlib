from __future__ import annotations
from warnings import deprecated
from enum import (
    StrEnum,
    auto,
)


class SeriesCategory(StrEnum):
    """
    Represents the top-level category of a card series.

    Values are stored as lowercase slugs in the database.
    Use the `label` property for human-readable display strings.
    """
    
    TCG      = "official" # Depricated, use SeriesCategory.OFFICIAL
    OFFICIAL = auto()
    POCKET   = auto()
    CUSTOM   = auto()

    @property
    def label(self) -> str:
        """Human-readable display label."""
        return _DISPLAY_LABELS[self.value]

    @property
    def is_official(self) -> bool:
        return self is SeriesCategory.OFFICIAL
    
    @property
    def is_pocket(self) -> bool:
        return self is SeriesCategory.POCKET

    @property
    def is_custom(self) -> bool:
        return self is SeriesCategory.CUSTOM
    
    @property
    @deprecated("Depricated // Use SeriesCategory.is_official")
    def is_tcg(self) -> bool:
        return self is SeriesCategory.TCG
    

_DISPLAY_LABELS: dict[SeriesCategory, str] = {
    SeriesCategory.OFFICIAL: "Official TCG",
    SeriesCategory.POCKET:   "Pocket TCG",
    SeriesCategory.CUSTOM:   "Custom Cards",
}

