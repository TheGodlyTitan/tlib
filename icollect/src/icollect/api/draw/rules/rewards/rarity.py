from __future__ import annotations
from typing import Any
from pydantic import (
    model_validator,
    BaseModel,
    Field
)

from lib.enums import coerce_enum, CardRarity

from .entry import RewardEntry


type RarityEntryMap = dict[CardRarity, RewardEntry]


class RarityRewards(BaseModel):
    """
    Rarity-based reward table for draws.

    Rarities not explicitly listed earn no reward.

    Attributes
    ----------
    rarities : `RarityEntryMap`
        Reward bundle per rarity, keyed by rarity.
    """

    rarities: RarityEntryMap = Field(
        default_factory=dict
    )

    @model_validator(mode="before")
    @classmethod
    def _parse(cls, value: Any) -> Any:
        """
        Normalise the wrapperless YAML shorthand into `rarities`.

        Rarity slugs sit as top-level keys directly under
        `rarity_rewards:`, and are coerced to `CardRarity` here.

        Returns
        -------
        `Any`
            A dict keyed by `"rarities"`, or `value` unchanged if it was
            already in that shape.

        Raises
        ------
        `ValueError`
            If a shorthand key matches no `CardRarity` member.
        """
        if isinstance(value, dict) and "rarities" not in value:
            return {
                "rarities": {
                    coerce_enum(CardRarity, k): v for k, v in value.items()
                }
            }
        return value

    def resolve(self, rarity: CardRarity) -> RewardEntry | None:
        """
        Return the reward bundle for a rarity.

        Returns
        -------
        `RewardEntry` | `None`
            The bundle, or `None` for a rarity the table does not list.
        """
        return self.rarities.get(rarity)