from __future__ import annotations

from scrydex.lib import ScrydexEnum


__all__ = (
    "RegulationMark",
)


class RegulationMark(ScrydexEnum):
    """The regulation mark printed on a Pokemon TCG card."""

    A = "A"
    B = "B"
    C = "C"
    D = "D"
    E = "E"
    F = "F"
    G = "G"
    H = "H"
    I = "I"  # noqa: E741 -- the API's own regulation mark, not a variable
    J = "J"
