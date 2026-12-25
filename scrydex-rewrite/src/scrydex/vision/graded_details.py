from __future__ import annotations

from scrydex.lib import GradingCompany
from .model import VisionModel


__all__ = (
    "GradedDetails",
)


class GradedDetails(VisionModel):
    """What the vision endpoint read off a graded slab's label."""
    company:        GradingCompany
    grade_code:     str
    grade_label:    str
    grade_number:   str
    year:           str
    cert:           str
