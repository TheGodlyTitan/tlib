from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "Variant",
)


class Variant(ScrydexEnum):
    """A printing variant a Magic: The Gathering card exists in."""

    NORMAL           = "normal"
    FOIL             = "foil"
    ETCHED_FOIL      = "etchedFoil"
    SERIALIZED_FOIL  = "serializedFoil"
    SERIALIZED       = "serialized"
    PRERELEASE_STAMP = "prereleaseStamp"
    JAPANESE_ALT_ART = "japaneseAltArt"