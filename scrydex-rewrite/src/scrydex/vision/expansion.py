from __future__ import annotations

from .model import VisionModel


__all__ = (
    "VisionExpansion",
)


class VisionExpansion(VisionModel):
    """The expansion a vision match belongs to."""
    id:     str
    name:   str
