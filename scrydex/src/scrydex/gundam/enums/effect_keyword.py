from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "EffectKeyword",
)


class EffectKeyword(ScrydexEnum):
    """A named keyword ability a Gundam Card Game effect carries."""

    HIGH_MANEUVER = "High-Maneuver"
    BREACH_1      = "Breach 1"
    REPAIR_2      = "Repair 2"
    REPAIR_1      = "Repair 1"
    BLOCKER       = "Blocker"
    BREACH_3      = "Breach 3"
    FIRST_STRIKE  = "First Strike"
    SUPPRESSION   = "Suppression"
    BREACH_2      = "Breach 2"
    SUPPORT_1     = "Support 1"
    REPAIR        = "Repair"
    BREACH        = "Breach"
    SUPPORT       = "Support"
    FIRST         = "First"
    BREACH_4      = "Breach 4"
    BREACH_5      = "Breach 5"
    SUPPORT_2     = "Support 2"
    REPAIR_3      = "Repair 3"
    SUPPORT_3     = "Support 3"