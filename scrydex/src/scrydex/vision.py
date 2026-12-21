"""Response models for cross-game card identification from an image."""
from __future__ import annotations

from .models import (
    ScrydexModel,
    CardImage,
)

# one_piece and gundam have no Supertype.
from . import (
    riftbound,
    lorcana,
    pokemon,
    mtg,
)

from .lib import (
    GradingCompany,
    LanguageCode,
    PriceType,
    TCG,
)


__all__ = (
    "VisionSupertype",
    "VisionModel",
    "GradedDetails",
    "VisionAnalysis",
    "VisionExpansion",
    "VisionCard",
    "VisionMatches",
    "VisionResponse",
)


type VisionSupertype = (
    pokemon.Supertype
    | mtg.Supertype
    | lorcana.Supertype
    | riftbound.Supertype
)
"""Every game's `Supertype` that the API serves one for, as one
annotation."""


class VisionModel(ScrydexModel):
    """Base for every vision model, so a caller can tell one apart."""
    pass


class GradedDetails(VisionModel):
    """What the vision endpoint read off a graded slab's label."""
    company:        GradingCompany
    grade_code:     str
    grade_label:    str
    grade_number:   str
    year:           str
    cert:           str


class VisionAnalysis(VisionModel):
    """What the vision endpoint made of one image."""
    type:           PriceType
    game:           TCG
    language_code:  LanguageCode
    graded_details: GradedDetails | None = None


class VisionExpansion(VisionModel):
    """The expansion a vision match belongs to."""
    id:     str
    name:   str


class VisionCard(VisionModel):
    """One card the vision endpoint matched an image to."""
    id:         str
    name:       str
    supertype:  VisionSupertype
    images:     list[CardImage]
    expansion:  VisionExpansion


class VisionMatches(VisionModel):
    """One matched card, and how well the image matched it."""
    score:  float
    card:   VisionCard


class VisionResponse(VisionModel):
    """One vision image analysis, as the API serves it."""
    analysis:   VisionAnalysis
    matches:    VisionMatches
