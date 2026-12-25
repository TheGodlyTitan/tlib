from __future__ import annotations

from .analysis import VisionAnalysis
from .matches import VisionMatches
from .model import VisionModel


__all__ = (
    "VisionResponse",
)


class VisionResponse(VisionModel):
    """One vision image analysis, as the API serves it."""
    analysis:   VisionAnalysis
    matches:    VisionMatches
