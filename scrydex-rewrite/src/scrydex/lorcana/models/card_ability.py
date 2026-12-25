from __future__ import annotations

from .base import LorcanaModel


__all__ = (
    "LorcanaCardAbility",
)


class LorcanaCardAbility(LorcanaModel):
    """One named ability printed on a Disney Lorcana card."""

    name: str
    text: str