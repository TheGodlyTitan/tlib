from __future__ import annotations
from datetime import datetime

from scrydex.one_piece import (
    RarityCode,
    Attribute,
    CardType,
    Subtype,
    Rarity,
    Color,
    Tag,
)
from scrydex.lib import Language, LanguageCode
from .card_variant import OnePieceCardVariant
from .expansion import OnePieceExpansion
from .base import OnePieceModel
from scrydex.models import CardEntity
from scrydex.models import CardImage


__all__ = (
    "OnePieceCard",
)


class OnePieceCard(CardEntity, OnePieceModel):
    """One One Piece Card Game card, as the API serves it.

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
    number:                 str | None
    printed_number:         str | None
    cost:                   str | None
    power:                  str | None
    life:                   str | None
    counter:                str | None
    attribute:              Attribute | None
    type:                   CardType
    colors:                 list[Color]
    subtypes:               list[Subtype]
    printings:              list[str]
    tags:                   list[Tag]
    rarity:                 Rarity | None
    rarity_code:            RarityCode | None
    rules:                  list[str]
    images:                 list[CardImage[OnePieceModel]]
    expansion:              OnePieceExpansion
    language:               Language
    language_code:          LanguageCode
    expansion_sort_order:   int
    variants:               list[OnePieceCardVariant]
    fetched_at:             datetime
