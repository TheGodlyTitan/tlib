from __future__ import annotations

from pydantic import BaseModel

from .rarity import RarityRewards
from .variants import (
    VariantMultipliers,
    VariantRewards,
)
from .bonuses import BonusRewards


class RewardsConfig(BaseModel):
    """
    Draw system rewards configuration.

    Attributes
    ----------
    rarity_rewards : `RarityRewards`
        Per-rarity reward table. Rarities not listed earn no reward.
    variant_rewards : `VariantRewards`
        Flat currency bonuses granted for pulling a non-default
        variant, on top of the rarity reward and multiplier.
    variant_multipliers : `VariantMultipliers`
        XP/coin multipliers applied on top of the base rarity reward,
        keyed by variant. Variants not listed default to 1.0.
    bonus_rewards : `BonusRewards`
        Discrete named bonuses that stack on top of the base reward,
        multiplier, and variant reward.
    """
    rarity_rewards:      RarityRewards
    variant_rewards:     VariantRewards
    variant_multipliers: VariantMultipliers
    bonus_rewards:       BonusRewards