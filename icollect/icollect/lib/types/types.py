"""
Types
~~~~~
Unorganized types contained here until its reasonable 
enough to seperate out into there own module container
"""
from __future__ import annotations

from lib.enums import (
    SettingValue,
    CardRarity,
    Currency,
    Setting,
)


__all__ = (
    "CurrencyAmounts",
    "RarityChances",
    "SettingValues",
)


# ── Enum Mappings ─────────────────────────────────────────────────────────────

type CurrencyAmounts = dict[Currency, int]
type RarityChances   = dict[CardRarity, float]
type SettingValues   = dict[Setting, SettingValue]

