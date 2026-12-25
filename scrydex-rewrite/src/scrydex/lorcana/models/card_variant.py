from __future__ import annotations

from scrydex.models import CardVariant
from scrydex.lorcana import Variant
from .base import LorcanaModel


__all__ = (
    "LorcanaCardVariant",
)


LorcanaCardVariant = CardVariant[LorcanaModel, Variant]
"""One printing variant of a Disney Lorcana card, with its market data.

Exactly the shared `CardVariant` shape, so this is the shared model
scoped to this game rather than a class of its own: a `CardVariant`,
a `LorcanaModel` and a `SharedModel`, with its images, marketplaces,
pop reports and prices all scoped to this game too.
"""
