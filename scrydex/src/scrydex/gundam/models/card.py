from __future__ import annotations
from datetime import datetime

from scrydex.lib import (
    LanguageCode,
    Language
)
from scrydex.gundam import (
    RarityCode,
    CardType,
    Rarity,
    Color,
    Trait,
    Zone,
)

from .card_variant import GundamCardVariant
from .card_effect import GundamCardEffect
from .expansion import GundamExpansion
from scrydex.models import CardImage
from .base import GundamModel
from scrydex.models import CardEntity
from scrydex.lib import ListOrEmpty, ApiDate


__all__ = (
    "GundamCard",
)


class GundamCard(CardEntity, GundamModel):
    """One Gundam Card Game card, as the API serves it.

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
    type:                   CardType | None
    number:                 str
    printed_number:         str
    rarity_code:            RarityCode
    rarity:                 Rarity
    block:                  str | None
    level:                  str | None
    cost:                   str | None
    converted_cost:         int | None
    colors:                 list[Color]
    effects:                list[GundamCardEffect]
    rules:                  ListOrEmpty[str]
    zones:                  list[Zone]
    traits:                 list[Trait]
    link:                   str | None
    attack_points:          str | None
    hit_points:             str | None
    release_date:           ApiDate
    source_title:           str | None
    origin:                 str | None
    images:                 list[CardImage[GundamModel]]
    expansion:              GundamExpansion
    language:               Language
    language_code:          LanguageCode
    expansion_sort_order:   int
    printings:              list[str]
    variants:               list[GundamCardVariant]
    fetched_at:             datetime

