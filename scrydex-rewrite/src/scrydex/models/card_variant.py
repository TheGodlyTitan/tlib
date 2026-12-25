from __future__ import annotations

from pydantic import Field

from scrydex.lib import ScrydexEnum

from .tcg import TCGModel
from .shared import SharedModel
from .card_marketplace import CardMarketplace
from .pop_report import PopulationReport
from .card_image import CardImage
from .card_price import CardPrice


__all__ = (
    "CardVariant",
)


class CardVariant[D: TCGModel, V: ScrydexEnum](SharedModel):
    """One printing variant of a card, with its market data.

    The same shape in every game, which differ only in the enum
    ``name`` validates into -- each game's own `Variant` -- and in the
    field one or two of them add. Generic over both the game and that
    enum, and the game is what scopes the four nested shared models:
    in ``CardVariant[PokemonModel, Variant]`` the images are
    `CardImage[PokemonModel]` and the prices `CardPrice[PokemonModel]`.

    A game whose variant is exactly this shape binds its public name
    to the subscription; one that adds a field subclasses it.

    Attributes
    ----------
    name : `V`
        Which printing this is, in the game's own `Variant` enum.
    images : `list[CardImage]`
        The variant's own images, scoped to its game.
    marketplaces : `list[CardMarketplace]`
        Where this printing is sold.
    pop_reports : `list[PopulationReport]`
        One report per grading company. Empty both on a card the
        account's plan does not reach reports for and on one nobody has
        graded.
    prices : `list[CardPrice]`
        One quote per condition and grade the marketplaces carry.
    """

    name:         V
    images:       list[CardImage[D]]
    marketplaces: list[CardMarketplace[D]]
    pop_reports:  list[PopulationReport[D]] = Field(default_factory=list)
    prices:       list[CardPrice[D]]
