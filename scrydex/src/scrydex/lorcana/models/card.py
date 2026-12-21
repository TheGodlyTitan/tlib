from __future__ import annotations
from typing import Any
from datetime import datetime

from scrydex.lorcana import (
    LanguageCode,
    Supertype,
    Language,
    Subtype,
    InkType,
    Rarity,
)
from .card_legality import LorcanaCardLegality
from .card_ability import LorcanaCardAbility
from .card_keyword import LorcanaCardKeyword
from .card_variant import LorcanaCardVariant
from .expansion import LorcanaExpansion
from scrydex.models import CardImage
from .base import LorcanaModel
from scrydex.models import CardEntity
from scrydex.lib import ApiDate


__all__ = (
    "LorcanaCard",
)


class LorcanaCard(CardEntity, LorcanaModel):
    """One Disney Lorcana card, as the API serves it.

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
    version:                str | None
    number:                 str
    printed_number:         str
    ink_types:              list[InkType]
    supertype:              Supertype
    subtypes:               list[Subtype]
    rarity:                 Rarity
    cost:                   str
    strength:               str | None
    willpower:              str | None
    lore_value:             str | None
    keywords:               list[LorcanaCardKeyword]
    abilities:              list[LorcanaCardAbility]
    # No recorded card carries a rule, so there is nothing to model yet.
    rules:                  list[Any]
    source:                 str
    flavor_text:            str | None
    artists:                list[str]
    legalities:             list[LorcanaCardLegality]
    release_date:           ApiDate
    images:                 list[CardImage[LorcanaModel]]
    expansion:              LorcanaExpansion
    language:               Language
    language_code:          LanguageCode
    expansion_sort_order:   int
    variants:               list[LorcanaCardVariant]
    fetched_at:             datetime


