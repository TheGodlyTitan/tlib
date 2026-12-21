from __future__ import annotations

from .enums import ScrydexEnum


__all__ = (
    "PriceType",
)


class PriceType(ScrydexEnum):
    """Whether a price is for a raw card or a graded one."""

    RAW    = "raw"
    GRADED = "graded"
