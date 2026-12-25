from __future__ import annotations
from typing import Any
from datetime import datetime

from scrydex.mtg import (
    Supertype,
    CardType,
    Keyword,
    Layout,
    Rarity,
    Color,
)
from scrydex.lib import Language, LanguageCode
from .card_variant import MTGCardVariant
from .card_ruling import MTGCardRuling
from .expansion import MTGExpansion
from scrydex.models import CardImage
from .base import MTGModel
from scrydex.models import CardEntity


__all__ = (
    "MTGCard",
)


class MTGCard(CardEntity, MTGModel):
    """One Magic: The Gathering card, as the API serves it.

    Attributes
    ----------
    expansion_sort_order : `int`
        Where the card falls in its expansion's own order.
    fetched_at : `datetime`
        When the payload this card was built from was received. Added
        by the SDK; the API does not send it.
    """

    id:                     str
    name:                   str
    supertypes:             list[Supertype]
    subtypes:               list[str]
    types:                  list[CardType]
    type:                   str | None
    number:                 str
    color_identity:         list[Color]
    colors:                 list[Color]
    mana_cost:              str | None
    mana_value:             int | None
    power:                  str | None
    toughness:              str | None
    rules:                  list[str]
    rarity:                 Rarity | None
    artist:                 str | None
    keywords:               list[Keyword]
    layout:                 Layout
    faces:                  list[Any]
    images:                 list[CardImage[MTGModel]]
    variants:               list[MTGCardVariant]
    rulings:                list[MTGCardRuling]
    expansion:              MTGExpansion
    language:               Language
    language_code:          LanguageCode
    expansion_sort_order:   int
    fetched_at:             datetime

