from __future__ import annotations

from scrydex.lib import (
    LanguageCode,
    PriceType,
    TCG,
)

from .graded_details import GradedDetails
from .model import VisionModel


__all__ = (
    "VisionAnalysis",
)


class VisionAnalysis(VisionModel):
    """What the vision endpoint made of one image."""
    type:           PriceType
    game:           TCG
    language_code:  LanguageCode
    graded_details: GradedDetails | None = None
