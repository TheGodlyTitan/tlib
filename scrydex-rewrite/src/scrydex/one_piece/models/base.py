from __future__ import annotations

from scrydex.models import TCGModel


__all__ = (
    "OnePieceModel",
)


class OnePieceModel(TCGModel):
    """Base for every One Piece model in this SDK.

    A direct child of `TCGModel`, which is what makes it this game's
    base: it is what every shared model this game uses is scoped by,
    and what an `isinstance` check against one game's models tests.
    Carries no shared behaviour.
    """
    pass
