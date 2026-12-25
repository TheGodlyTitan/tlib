from __future__ import annotations

from pydantic import (
    NonNegativeInt,
    BaseModel,
    Field,
)

from lib.enums import CardRarity


type RarityCoins = dict[CardRarity, NonNegativeInt]


class DiscardConfig(BaseModel):
    """
    Discard reward configuration.

    Attributes
    ----------
    coins : `RarityCoins`
        Coins paid for throwing away a card of each rarity. A rarity
        with no entry pays nothing.
    """

    coins: RarityCoins = Field(
        default_factory=dict,
    )

    def resolve(self, rarity: CardRarity) -> int:
        """
        Return the coins a discard of this rarity pays.

        Returns
        -------
        `int`
            The payout, or zero for a rarity the table does not list.
        """
        return self.coins.get(rarity, 0)
