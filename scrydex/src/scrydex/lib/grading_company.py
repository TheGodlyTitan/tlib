from __future__ import annotations

from .enums import ScrydexEnum


__all__ = (
    "GradingCompany",
)


class GradingCompany(ScrydexEnum):
    """A company whose grades the API reports."""

    PSA  = "PSA"
    CGC  = "CGC"
    BGS  = "BGS"
    TAG  = "TAG"
    SGC  = "SGC"
    PGC  = "PGC"
    ACE  = "ACE"
    AGS  = "AGS"
    CCIC = "CCIC"
    DGS  = "DGS"
    PCG  = "PCG"
    AOG  = "AOG"
