from __future__ import annotations

from scrydex.lib import ApiDate
from .base import MTGModel


__all__ = (
    "MTGCardRuling",
)


class MTGCardRuling(MTGModel):
    """One official ruling on a Magic: The Gathering card."""

    date: ApiDate
    text: str
