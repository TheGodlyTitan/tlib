from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "ProductVariant",
)


class ProductVariant(ScrydexEnum):
    """Which printing of a Pokemon TCG sealed product a price belongs to."""

    NORMAL         = "normal"
    UNLIMITED      = "unlimited"
    FIRST_EDITION  = "firstEdition"
    SHADOWLESS     = "shadowless"
    GREEN_WING     = "greenWing"
    POKEMON_CENTER = "pokemonCenter"