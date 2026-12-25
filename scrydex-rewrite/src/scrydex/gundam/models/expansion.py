from __future__ import annotations
from datetime import datetime

from pydantic import HttpUrl

from scrydex.lib import LanguageCode, Language
from scrydex.gundam import ExpansionType
from .base import GundamModel
from scrydex.models import ExpansionEntity
from scrydex.lib import ApiDate


__all__ = (
    "GundamExpansion",
)


class GundamExpansion(ExpansionEntity, GundamModel):
    """One Gundam Card Game expansion, as the API serves it.

    Attributes
    ----------
    fetched_at : `datetime`
        When the payload this expansion was built from was received.
        Added by the SDK; the API does not send it.
    """

    id:             str
    name:           str
    code:           str
    type:           ExpansionType
    total:          int
    release_date:   ApiDate
    logo:           HttpUrl | None
    symbol:         HttpUrl | None
    language:       Language | None
    language_code:  LanguageCode | None
    fetched_at:     datetime
