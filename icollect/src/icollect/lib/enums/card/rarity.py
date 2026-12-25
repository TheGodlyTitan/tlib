from __future__ import annotations

from enum import (
    StrEnum,
    auto
)


class CardRarity(StrEnum):
    """
    Represents the rarity of an official Pokémon TCG card.

    Values are stored as prefixed slugs in the database (e.g. "tcg_common", "pkt_rare").
    Use the `label` property for human-readable display strings (e.g. "Rare").
    """

    # ── TCG Rarities  ─────────────────────────────────────────────────────────
    
    # Standard
    TCG_COMMON                    = auto()
    TCG_UNCOMMON                  = auto()
    TCG_RARE                      = auto()
    TCG_BLACK_STAR_PROMO          = auto()
    # Holo 
    TCG_RARE_HOLO                 = auto()
    TCG_RARE_HOLO_STAR            = auto()
    TCG_RARE_HOLO_EX              = auto()
    TCG_RARE_HOLO_GX              = auto()
    TCG_RARE_HOLO_V               = auto()
    TCG_RARE_HOLO_VMAX            = auto()
    TCG_RARE_HOLO_VSTAR           = auto()
    TCG_RARE_HOLO_LV_X            = auto()
    # Shiny
    TCG_RARE_SHINING              = auto()
    TCG_RARE_SHINY                = auto()
    TCG_RARE_SHINY_GX             = auto()
    TCG_SHINY_RARE                = auto()
    TCG_SHINY_ULTRA_RARE          = auto()
    # Ultra / Secret
    TCG_DOUBLE_RARE                = auto()
    TCG_RARE_ULTRA                = auto()
    TCG_RARE_SECRET               = auto()
    TCG_RARE_RAINBOW              = auto()
    TCG_ULTRA_RARE                = auto()
    TCG_HYPER_RARE                = auto()
    # Illustration
    TCG_ILLUSTRATION_RARE         = auto()
    TCG_SPECIAL_ILLUSTRATION_RARE = auto()
    # Mechanic-Specific
    TCG_RARE_BREAK                = auto()
    TCG_RARE_PRIME                = auto()
    TCG_RARE_PRISM_STAR           = auto()
    TCG_RARE_ACE                  = auto()
    TCG_ACE_SPEC_RARE             = auto()
    TCG_AMAZING_RARE              = auto()
    TCG_RADIANT_RARE              = auto()
    TCG_LEGEND                    = auto()
    TCG_CLASSIC_COLLECTION        = auto()
    # Modern Speciality
    TCG_MEGA_ATTACK_RARE          = auto()
    TCG_MEGA_HYPER_RARE           = auto()
    TCG_BLACK_WHITE_RARE          = auto()
    
    # ── Pocket Rarities  ──────────────────────────────────────────────────────
    
    # Standard
    PKT_PROMO                     = auto()
    PKT_COMMON                    = auto()
    PKT_UNCOMMON                  = auto()
    PKT_RARE                      = auto()
    # Rares+
    PKT_DOUBLE_RARE               = auto()
    PKT_ILLUSTRATION_RARE         = auto()
    PKT_SPECIAL_ILLUSTRATION_RARE = auto()
    PKT_SUPER_RARE                = auto()
    PKT_IMMERSIVE_RARE            = auto()
    PKT_CROWN_RARE                = auto()
    # Shiny
    PKT_SHINY_RARE                = auto()
    PKT_SHINY_SUPER_RARE          = auto()
    
    # ── Properties ────────────────────────────────────────────────────────────
    
    @property
    def label(self) -> str:
        """Human-readable display label, with the tcg_/pkt_ prefix stripped."""
        if self in _LABEL_OVERRIDES:
            return _LABEL_OVERRIDES[self]
        name = self.name.split("_", 1)[1] if "_" in self.name else self.name
        return name.replace("_", " ").title()
    
    # ── Checks ────────────────────────────────────────────────────────────────
    
    def is_common(self) -> bool:
        return self in (
            CardRarity.TCG_COMMON, 
            CardRarity.PKT_COMMON
        )

    def is_uncommon(self) -> bool:
        return self in (
            CardRarity.TCG_UNCOMMON, 
            CardRarity.PKT_UNCOMMON
        )

    def is_rare(self) -> bool:
        return self in (
            CardRarity.TCG_RARE, 
            CardRarity.PKT_RARE
        )

    def is_promo(self) -> bool:
        return self in (
            CardRarity.TCG_BLACK_STAR_PROMO, 
            CardRarity.PKT_PROMO
        )

    def is_rare_plus(self) -> bool:
        return not (
            self.is_common() 
            or self.is_uncommon()
            or self.is_rare() 
            or self.is_promo()
        )


_LABEL_OVERRIDES: dict[CardRarity, str] = {
    CardRarity.TCG_RARE_HOLO_VMAX:  "Rare Holo VMAX",
    CardRarity.TCG_RARE_HOLO_VSTAR: "Rare Holo VSTAR",
    CardRarity.TCG_RARE_HOLO_EX:    "Rare Holo EX",
    CardRarity.TCG_RARE_HOLO_GX:    "Rare Holo GX"
}