from __future__ import annotations

from pydantic import Field

from ...models import Image, ScrydexModel
from .expansion import PokemonExpansion

__all__ = ("PokemonProduct",)


class PokemonProductPriceTrend(ScrydexModel):
    """One window of movement on one price.

    Part of the ``price_trends`` feature, which Starter does not include
    (usage.md "Feature gating"), so the whole block is optional above:
    an account that cannot see trends gets a price without them rather
    than a validation failure.
    """

    price_change: float | None = None
    percent_change: float | None = None


class PokemonProductPriceTrends(ScrydexModel):
    days_1: PokemonProductPriceTrend | None = None
    days_7: PokemonProductPriceTrend | None = None


class PokemonProductPrice(ScrydexModel):
    """Sealed product prices. Not shared with the card's own price block.

    Generalising pricing across the domains is explicitly post-v1.0 work,
    to be done with two domains in front of it rather than one, so this
    states its own fields (models.md "No shared card parent").
    """

    condition: str | None = None
    is_perfect: bool = False
    is_signed: bool = False
    is_error: bool = False
    type: str | None = None
    low: float | None = None
    market: float | None = None
    currency: str | None = None
    trends: PokemonProductPriceTrends | None = None


class PokemonProductVariant(ScrydexModel):
    name: str
    prices: list[PokemonProductPrice] = Field(default_factory=list)


class PokemonProduct(ScrydexModel):
    """``GET /pokemon/v1/sealed/{id}``.

    Validated against the one sealed record this project holds, ``me1-s1``
    in the stage 7 corpus. Everything beyond the identity is optional,
    because one record cannot say which fields the API always sends.
    """

    id: str
    name: str
    type: str | None = None
    description: str | None = None
    images: list[Image] = Field(default_factory=list)
    expansion: PokemonExpansion | None = None
    expansion_sort_order: int | None = None
    variants: list[PokemonProductVariant] = Field(default_factory=list)
