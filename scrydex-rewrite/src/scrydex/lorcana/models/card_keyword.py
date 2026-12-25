from __future__ import annotations

from .base import LorcanaModel


__all__ = (
    "LorcanaCardKeyword",
)


class LorcanaCardKeyword(LorcanaModel):
    """One keyword printed on a Disney Lorcana card."""

    name: str
    text: str | None = None