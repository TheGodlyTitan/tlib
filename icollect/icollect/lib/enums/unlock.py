from __future__ import annotations
from enum import (
    StrEnum,
    auto,
)


class Unlock(StrEnum):
    """
    Identifies a feature a player earns by levelling up.

    Values are stored as lowercase slugs in `player_unlocks` and used
    as keys for emoji config mapping.

    The level each one arrives at is not here. It lives in
    `leveling.yml`, because the curve is expected to be retuned and a
    member's identity is not — code names the member, an operator
    moves the level.

    Members
    -------
    WISHLIST:
        Advertise the prints you are looking for.
    LOTTERY:
        Buy tickets into a recurring prize draw.
    TRADING:
        Swap copies directly with another player.
    MARKETPLACE:
        List copies for sale at a fixed price.
    AUCTION_HOUSE:
        List copies for competitive bidding.
    WONDER_SWAP:
        Trade a copy away for an unknown one in return.
    CARD_GRADING:
        Have a copy appraised and sealed at a grade.
    COPY_SHOWCASE:
        Put chosen copies on display on your profile.
    QUESTS:
        Take on objectives for rewards.
    ITEM_SHOP:
        Spend currency on items and consumables.
    FOIL_FORGE:
        Craft foil variants from the copies you hold.
    COINFLIPS:
        Wager against another player on a coin toss.
    """

    WISHLIST      = auto()
    LOTTERY       = auto()
    TRADING       = auto()
    MARKETPLACE   = auto()
    AUCTION_HOUSE = auto()
    WONDER_SWAP   = auto()
    CARD_GRADING  = auto()
    COPY_SHOWCASE = auto()
    QUESTS        = auto()
    ITEM_SHOP     = auto()
    FOIL_FORGE    = auto()
    COINFLIPS     = auto()

    @property
    def label(self) -> str:
        """Human-readable display label — e.g. ITEM_SHOP → 'Item Shop'."""
        return self.name.replace("_", " ").title()
