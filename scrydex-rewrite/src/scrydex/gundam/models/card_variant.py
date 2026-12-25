from __future__ import annotations

from scrydex.models import CardVariant
from scrydex.gundam import Variant
from .base import GundamModel


__all__ = (
    "GundamCardVariant",
)


class GundamCardVariant(CardVariant[GundamModel, Variant]):
    """One printing variant of a Gundam Card Game card, with its market
    data.

    The shared `CardVariant`, scoped to this game, plus the one field
    Gundam adds. A real class rather than an alias because it carries
    something of its own; it is still a `CardVariant` and a
    `GundamModel`.

    Attributes
    ----------
    printings : `list[str]`
        The expansions this variant was printed in.
    """

    printings: list[str]
