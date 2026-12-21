from __future__ import annotations
from datetime import datetime

from scrydex.pokemon import (
    RegulationMark,
    LanguageCode,
    EnergyType,
    RarityCode,
    Supertype,
    Language,
    Subtype,
    Rarity,
    Variant,
)
from .expansion import PokemonExpansion, PokemonExpansionTranslation
from .card_additional_number import PokemonCardAdditionalNumber
from .card_legality import PokemonCardLegality
from .card_modifier import PokemonCardModifier
from .card_variant import PokemonCardVariant
from .card_ability import PokemonCardAbility
from .card_attack import PokemonCardAttack
from scrydex.models import CardImage
from .base import PokemonModel
from scrydex.models import CardEntity
from scrydex.lib import ListOrEmpty, StrList


__all__ = (
    "PokemonCard",
    "PokemonCardTranslation",
)


class PokemonCardTranslation(PokemonModel):
    """One Pokemon TCG card's text in a second language."""

    name:           str
    supertype:      Supertype
    subtypes:       ListOrEmpty[Subtype]
    types:          ListOrEmpty[EnergyType]
    rules:          ListOrEmpty[str]
    abilities:      list[PokemonCardAbility]
    attacks:        list[PokemonCardAttack]
    weaknesses:     list[PokemonCardModifier]
    resistances:    list[PokemonCardModifier]
    retreat_cost:   ListOrEmpty[EnergyType]
    evolves_from:   StrList
    flavor_text:    str | None
    rarity:         Rarity | None
    expansion:      PokemonExpansionTranslation


class PokemonCard(CardEntity, PokemonModel):
    """One Pokemon TCG card, as the API serves it.

    Attributes
    ----------
    expansion_sort_order : `int`
        Where the card falls in its expansion's own order.
    fetched_at : `datetime`
        When the payload this card was built from was received. Added
        by the SDK; the API does not send it.
    """

    id:                         str
    name:                       str
    supertype:                  Supertype
    subtypes:                   ListOrEmpty[Subtype]
    types:                      list[EnergyType]
    hp:                         str | None
    evolves_from:               StrList
    abilities:                  list[PokemonCardAbility]
    attacks:                    list[PokemonCardAttack]
    weaknesses:                 list[PokemonCardModifier]
    resistances:                list[PokemonCardModifier]
    retreat_cost:               list[EnergyType]
    converted_retreat_cost:     int | None
    rules:                      list[str]
    number:                     str | None
    printed_number:             str | None
    additional_numbers:         list[PokemonCardAdditionalNumber]
    rarity:                     Rarity | None
    rarity_code:                RarityCode | None
    artist:                     str | None
    national_pokedex_numbers:   list[int]
    regulation_mark:            RegulationMark | None
    legalities:                 list[PokemonCardLegality]
    flavor_text:                str | None
    images:                     list[CardImage[PokemonModel]]
    expansion:                  PokemonExpansion
    language:                   Language
    language_code:              LanguageCode
    expansion_sort_order:       int
    translation:                dict[str, PokemonCardTranslation] | None = None
    variants:                   list[PokemonCardVariant]
    fetched_at:                 datetime

    def variant_names(self) -> list[Variant]:
        """Return the name of every printing variant this card has."""
        return [v.name for v in self.variants]
