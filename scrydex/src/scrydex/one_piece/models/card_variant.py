from __future__ import annotations

from scrydex.models import CardVariant
from scrydex.one_piece import Variant
from .base import OnePieceModel


__all__ = (
    "OnePieceCardVariant",
)


class OnePieceCardVariant(CardVariant[OnePieceModel, Variant]):
    """One printing variant of a One Piece card, with its market data.

    The shared `CardVariant`, scoped to this game, plus the one field
    One Piece adds. A real class rather than an alias because it carries
    something of its own; it is still a `CardVariant` and a
    `OnePieceModel`.

    Attributes
    ----------
    printings : `list[str]`
        The expansions this variant was printed in.
    """

    printings: list[str]
