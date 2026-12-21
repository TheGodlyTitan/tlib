from __future__ import annotations
from datetime import datetime

from pydantic import HttpUrl

from scrydex.lorcana import (
    ExpansionType,
    LanguageCode,
    Language,
)
from .base import LorcanaModel
from scrydex.models import ExpansionEntity
from scrydex.lib import ApiDate


__all__ = (
    "LorcanaExpansion",
)


class LorcanaExpansion(ExpansionEntity, LorcanaModel):
    """One Disney Lorcana expansion, as the API serves it.

    Attributes
    ----------
    fetched_at : `datetime`
        When the payload this expansion was built from was received.
        Added by the SDK; the API does not send it.
    """

    id:             str
    name:           str
    type:           ExpansionType
    code:           str
    total:          int
    printed_total:  int | None
    release_date:   ApiDate
    language:       Language
    language_code:  LanguageCode
    logo:           HttpUrl
    fetched_at:     datetime
