from __future__ import annotations

from typing import Any

from pydantic import (
    model_validator,
    BaseModel, 
    Field, 
)

from utils.pydantic import Range
from lib.types import CurrencyAmounts


__all__ = (
    "VariantMultipliers",
    "VariantRewards",
)


class VariantMultipliers(BaseModel):
    """
    XP/coin multipliers applied on top of the base rarity reward.

    Only affects XP and coins. Variants not listed default to 1.0.

    Attributes
    ----------
    variants : `dict[str, Range]`
        Multiplier range granted per variant, keyed by variant name.
    """
    variants: dict[str, Range] = Field(
        default_factory=dict
    )

    @model_validator(mode="before")
    @classmethod
    def _parse(cls, value: Any) -> Any:
        """
        Normalise the YAML `{name, mult}` list shorthand into `variants`.

        Returns
        -------
        `Any`
            A dict keyed by `"variants"`, or `value` unchanged if it was
            not a list.
        """
        if isinstance(value, list):
            return {
                "variants": {
                    item["name"]: item["mult"] for item in value
                }
            }
        return value

    def resolve(self, variant: str) -> Range:
        """
        Return the multiplier range for a variant.

        Returns
        -------
        `Range`
            The range, or a fixed `1.0` range for an unlisted variant.
        """
        return self.variants.get(variant, Range(min=1.0, max=1.0))


class VariantRewards(BaseModel):
    """
    Flat currency rewards granted for pulling specific variants, on top
    of the rarity reward and multiplier.

    Variants not listed grant nothing.

    Attributes
    ----------
    variants : `dict[str, CurrencyAmounts]`
        Currency amounts granted per variant, keyed by variant name.
    """
    variants: dict[str, CurrencyAmounts] = Field(
        default_factory=dict
    )

    @model_validator(mode="before")
    @classmethod
    def _parse(cls, value: Any) -> Any:
        """
        Normalise the YAML `{name, currencies}` list shorthand.

        Returns
        -------
        `Any`
            A dict keyed by `"variants"`, or `value` unchanged if it was
            not a list.
        """
        if isinstance(value, list):
            return {
                "variants": {
                    item["name"]: item["currencies"] for item in value
                }
            }
        return value

    def resolve(self, variant: str) -> CurrencyAmounts:
        """
        Return the currency reward for a variant.

        Returns
        -------
        `CurrencyAmounts`
            The amounts, or an empty dict for an unlisted variant.
        """
        return self.variants.get(variant, {})