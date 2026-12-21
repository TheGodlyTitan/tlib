from __future__ import annotations

from scrydex.models import CardVariant
from scrydex.riftbound import Variant

from .base import RiftboundModel


__all__ = (
    "RiftboundCardVariant",
)


RiftboundCardVariant = CardVariant[RiftboundModel, Variant]
"""One printing variant of a Riftbound card, with its market data.

Exactly the shared `CardVariant` shape, so this is the shared model
scoped to this game rather than a class of its own: a `CardVariant`,
a `RiftboundModel` and a `SharedModel`, with its images, marketplaces,
pop reports and prices all scoped to this game too.
"""
