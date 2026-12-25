from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "ExpansionType",
)


class ExpansionType(ScrydexEnum):
    """What kind of release a Magic: The Gathering expansion is."""

    EXPANSION        = "expansion"
    PREMIUM_DECK     = "premium_deck"
    COMMANDER        = "commander"
    MEMORABILIA      = "memorabilia"
    MASTERPIECE      = "masterpiece"
    DRAFT_INNOVATION = "draft_innovation"
    BOX              = "box"
    ETERNAL          = "eternal"
    PROMO            = "promo"
    ALCHEMY          = "alchemy"
    MASTERS          = "masters"
    CORE             = "core"
    MINIGAME         = "minigame"
    TOKEN            = "token"
    FUNNY            = "funny"
    ARSENAL          = "arsenal"
    STARTER          = "starter"
    SPELLBOOK        = "spellbook"
    PLANECHASE       = "planechase"
    DUEL_DECK        = "duel_deck"
    FROM_THE_VAULT   = "from_the_vault"
    ARCHENEMY        = "archenemy"
    TREASURE_CHEST   = "treasure_chest"
    VANGUARD         = "vanguard"