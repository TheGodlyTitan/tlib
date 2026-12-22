from __future__ import annotations

from pydantic import Field, field_validator

from ...models import Image, ScrydexModel
from ..enums import (
    CardRarity,
    CardSubtype,
    CardSupertype,
    CardType,
    RegulationMark,
)
from .expansion import PokemonExpansion
from .marketplace import PokemonMarketplace


__all__ = (
    "PokemonCard",
)


class PokemonCardAttack(ScrydexModel):
    
    name: str
    cost: list[str] = Field(default_factory=list)
    converted_energy_cost: int | None = None
    text: str | None = None
    damage: str | None = None


class PokemonCardAbility(ScrydexModel):
    
    type: str
    name: str
    text: str


class PokemonCardWeakness(ScrydexModel):
    
    type: CardType
    value: str


class PokemonCardResistance(ScrydexModel):
    
    type: CardType
    value: str


class PokemonCardAdditionalNumber(ScrydexModel):
    """A number the card also carries, from a collection it was printed in.

    Found by the stage 7 sweep: the field is a list of objects, not of
    strings, on the thirty cards that have one.
    """

    name: str
    number: str
    printed_number: str | None = None


class PokemonCardLegality(ScrydexModel):
    
    format: str
    status: str
    

class PokemonCardVariant(ScrydexModel):
    
    name: str
    images: list[Image] = Field(default_factory=list)
    marketplaces: list[PokemonMarketplace] = Field(default_factory=list)
    prices: list = Field(default_factory=list)
    

class PokemonCard(ScrydexModel):

    # The projection of cache.md "Entity rows". A column exists where
    # something filters, sorts, joins or identifies on the field, and
    # everything else — images, variants, attacks, legalities — stays in
    # the payload, because a column per field is a migration for every
    # field the API adds and the corpus shows nothing to gain by lifting
    # any of them out.
    #
    # The expansion is the one reference: a card response embeds its whole
    # expansion, 75 times over per expansion across the corpus, and the
    # column replaces the block with a pointer to the row that holds it
    # once. It is re-inlined on read, so the dict handed to
    # ``model_validate`` is the dict the page carried.
    __table__ = "scrydex_pokemon_cards"
    __key__ = ("id", "language_code")
    __columns__ = (
        "name",
        "number",
        "printed_number",
        "rarity",
        "supertype",
        "artist",
        "expansion_sort_order",
    )
    __references__ = {"expansion": ("expansion_id", PokemonExpansion)}
    # The three the measurement in the proposal shows paying for
    # themselves: 330 ms of full scan for a rarity becomes 6.3 ms, and
    # 320 ms for a name becomes 0.15 ms. Nothing else until something
    # measures.
    __indexes__ = ("name", "rarity", "expansion_id")

    id: str
    name: str
    supertype: CardSupertype
    subtypes: list[CardSubtype] = Field(default_factory=list)
    types: list[CardType] = Field(default_factory=list)
    hp: str | None = None
    evolves_from: list[str] = Field(default_factory=list)
    abilities: list[PokemonCardAbility] = Field(default_factory=list)
    attacks: list[PokemonCardAttack] = Field(default_factory=list)
    weaknesses: list[PokemonCardWeakness] = Field(default_factory=list)
    resistances: list[PokemonCardResistance] = Field(default_factory=list)
    retreat_cost: list[str] = Field(default_factory=list)
    converted_retreat_cost: int | None = None
    rules: list[str] = Field(default_factory=list)
    number: str | None = None
    printed_number: str | None = None
    additional_numbers: list[PokemonCardAdditionalNumber] = Field(
        default_factory=list
    )
    rarity: CardRarity | None = None
    rarity_code: str | None = None
    artist: str | None = None
    national_pokedex_numbers: list[int] = Field(default_factory=list)
    regulation_mark: RegulationMark | None = None
    legalities: list[PokemonCardLegality] = Field(default_factory=list)
    flavor_text: str | None = None
    images: list[Image] = Field(default_factory=list)
    expansion: PokemonExpansion | None = None
    language: str | None = None
    language_code: str | None = None
    expansion_sort_order: int | None = None
    variants: list[PokemonCardVariant] = Field(default_factory=list)

    @field_validator("evolves_from", mode="before")
    @classmethod
    def _one_or_many(cls, value: object) -> object:
        """A list everywhere except Pokémon TCG Pocket, which sends a string.

        Found by the stage 7 sweep: 244 of 17,041 cards, every one of them a
        ``tcgp`` card, carry ``"Tangela"`` where the rest carry
        ``["Tangela"]``. Normalised rather than widened to
        ``str | list[str]``, so a caller never has to branch on which
        expansion a card came from.
        """
        return [value] if isinstance(value, str) else value
