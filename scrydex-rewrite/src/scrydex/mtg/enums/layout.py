from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "Layout",
)


class Layout(ScrydexEnum):
    """The physical layout of a Magic: The Gathering card."""

    NORMAL             = "normal"
    ART_SERIES         = "art_series"
    SAGA               = "saga"
    TOKEN              = "token"
    CASE               = "case"
    PREPARE            = "prepare"
    EMBLEM             = "emblem"
    DOUBLE_FACED_TOKEN = "double_faced_token"
    ADVENTURE          = "adventure"
    MODAL_DFC          = "modal_dfc"
    SPLIT              = "split"
    TRANSFORM          = "transform"
    REVERSIBLE_CARD    = "reversible_card"
    MELD               = "meld"
    PLANAR             = "planar"
    AFTERMATH          = "aftermath"
    SCHEME             = "scheme"
    CLASS              = "class"
    LEVELER            = "leveler"
    PROTOTYPE          = "prototype"
    MUTATE             = "mutate"
    FLIP               = "flip"
    VANGUARD           = "vanguard"
    HOST               = "host"
    AUGMENT            = "augment"