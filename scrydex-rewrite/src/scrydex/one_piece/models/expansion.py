from __future__ import annotations
from datetime import datetime

from pydantic import HttpUrl

from scrydex.lib import LanguageCode, Language
from scrydex.one_piece import ExpansionType
from .base import OnePieceModel
from scrydex.models import ExpansionEntity
from scrydex.lib import ApiDate


__all__ = (
    "OnePieceExpansion",
)


class OnePieceExpansion(ExpansionEntity, OnePieceModel):
    """One One Piece Card Game expansion, as the API serves it.

    Attributes
    ----------
    fetched_at : `datetime`
        When the payload this expansion was built from was received.
        Added by the SDK; the API does not send it.
    """

    id:                     str
    name:                   str
    type:                   ExpansionType
    total:                  int
    printed_total:          int | None
    total_unique_variants:  int | None
    release_date:           ApiDate
    logo:                   HttpUrl | None
    language:               Language | None
    language_code:          LanguageCode | None
    fetched_at:             datetime
