from __future__ import annotations
from datetime import datetime

from scrydex.models import (
    CardEntity,
    CardImage,
)

from scrydex.riftbound import (
    Supertype,
    CardType,
    Subtype,
    Domain,
    Rarity,
)

from scrydex.lib import (
    LanguageCode,
    ListOrEmpty,
    Language,
    ApiDate,
)

from .card_variant import RiftboundCardVariant
from .expansion import RiftboundExpansion
from .base import RiftboundModel


__all__ = (
    "RiftboundCard",
)


class RiftboundCard(CardEntity, RiftboundModel):
    """One Riftbound card, as the API serves it.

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
    number:                 str
    printed_number:         str
    energy:                 int | None
    might:                  int | None
    power:                  int | None
    might_bonus:            int | None
    domain:                 Domain | None
    domains:                ListOrEmpty[Domain]
    supertypes:             list[Supertype]
    type:                   CardType
    subtypes:               list[Subtype]
    artist:                 str
    rarity:                 Rarity
    rules:                  list[str]
    effect:                 str | None
    flavor_text:            str | None
    release_date:           ApiDate
    origin:                 str | None
    images:                 list[CardImage[RiftboundModel]]
    expansion:              RiftboundExpansion
    language:               Language
    language_name:          Language
    language_code:          LanguageCode
    expansion_sort_order:   int
    variants:               list[RiftboundCardVariant]
    fetched_at:             datetime
