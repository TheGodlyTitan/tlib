from __future__ import annotations

from scrydex.models import CardImage

from .expansion import VisionExpansion
from .supertype import VisionSupertype
from .model import VisionModel


__all__ = (
    "VisionCard",
)


class VisionCard(VisionModel):
    """One card the vision endpoint matched an image to."""
    id:         str
    name:       str
    supertype:  VisionSupertype
    # Unscoped: a match can be a card of any game.
    images:     list[CardImage]  # type: ignore[type-arg]
    expansion:  VisionExpansion
