from __future__ import annotations

# one_piece and gundam have no Supertype.
from scrydex.riftbound import Supertype as RiftboundSupertype
from scrydex.lorcana import Supertype as LorcanaSupertype
from scrydex.pokemon import Supertype as PokemonSupertype
from scrydex.mtg import Supertype as MTGSupertype


__all__ = (
    "VisionSupertype",
)


type VisionSupertype = (
    PokemonSupertype
    | MTGSupertype
    | LorcanaSupertype
    | RiftboundSupertype
)
"""Every game's `Supertype` that the API serves one for, as one
annotation."""
