from __future__ import annotations
from datetime import datetime

from pydantic import HttpUrl

from scrydex.riftbound import ExpansionType

from scrydex.models import ExpansionEntity

from scrydex.lib import (
    LanguageCode,
    Language,
    ApiDate,
)

from .base import RiftboundModel


__all__ = (
    "RiftboundExpansion",
)


class RiftboundExpansion(ExpansionEntity, RiftboundModel):
    """One Riftbound expansion, as the API serves it.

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
    logo:           HttpUrl | None
    language:       Language
    language_code:  LanguageCode
    fetched_at:     datetime
