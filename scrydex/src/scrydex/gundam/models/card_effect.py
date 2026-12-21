from __future__ import annotations

from scrydex.gundam import EffectKeyword, EffectTiming
from scrydex.lib import ListOrEmpty
from .base import GundamModel


__all__ = (
    "GundamCardEffect",
)


class GundamCardEffect(GundamModel):
    """One effect printed on a Gundam Card Game card."""

    keywords:   ListOrEmpty[EffectKeyword]
    timings:    ListOrEmpty[EffectTiming]
    text:       str