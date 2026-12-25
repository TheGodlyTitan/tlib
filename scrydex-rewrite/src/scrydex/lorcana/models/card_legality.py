from __future__ import annotations

from scrydex.lorcana import LegalityFormat, LegalityStatus
from .base import LorcanaModel


__all__ = (
    "LorcanaCardLegality",
)


class LorcanaCardLegality(LorcanaModel):
    """Whether a Disney Lorcana card is legal in one format.

    Attributes
    ----------
    status, legality : `LegalityStatus` | `None`
        The same answer under either key. The API has served it under
        both, so whichever arrived is the one that is set.
    """

    format: LegalityFormat
    status: LegalityStatus | None = None
    legality: LegalityStatus | None = None