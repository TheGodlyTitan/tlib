from __future__ import annotations

from .card import VisionCard
from .model import VisionModel


__all__ = (
    "VisionMatches",
)


class VisionMatches(VisionModel):
    """One matched card, and how well the image matched it."""
    score:  float
    card:   VisionCard
