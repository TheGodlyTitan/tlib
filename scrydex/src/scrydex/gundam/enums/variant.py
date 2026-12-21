from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "Variant",
)


class Variant(ScrydexEnum):
    """A printing variant a Gundam Card Game card exists in."""

    NORMAL            = "normal"
    HOLOFOIL          = "holofoil"
    ALT_ART           = "altArt"
    BETA              = "beta"
    LINK_RARE_ALT_ART = "linkRareAltArt"