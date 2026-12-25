from __future__ import annotations
from datetime import datetime

from pydantic import HttpUrl

from scrydex.mtg import ExpansionType
from scrydex.lib import ApiDate
from .base import MTGModel
from scrydex.models import ExpansionEntity


__all__ = (
    "MTGExpansion",
)


class MTGExpansion(ExpansionEntity, MTGModel):
    """One Magic: The Gathering expansion, as the API serves it.

    Carries no language pair, unlike every other game's expansion; the
    card carries its own.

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
    block:          str | None
    total:          int
    release_date:   ApiDate
    is_foil_only:   bool
    is_online_only: bool
    # An expansion embedded in a card may arrive without them.
    logo:           HttpUrl | None = None
    symbol:         HttpUrl | None = None
    fetched_at:     datetime
