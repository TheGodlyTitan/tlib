from __future__ import annotations

from enum import StrEnum


__all__ = (
    "RegulationMark",
)


class RegulationMark(StrEnum):
    """The letter that decides which format a card is legal in.

    The stage 7 corpus holds ``D`` to ``J``, every one of them in the
    thousands, and no ``A``, ``B`` or ``C``. That sweep was English — 17,041
    cards, all of them ``language: "English"`` — and the first three marks
    predate the English printings, which start at ``D``. The three are kept
    rather than removed because the API serves ``ja`` as well and the SDK
    passes the language through; a Japanese sweep is what would confirm
    them, and until one runs, a strict enum that rejects a Japanese card
    would be the worse mistake.
    """

    A = "A"
    B = "B"
    C = "C"
    D = "D"
    E = "E"
    F = "F"
    G = "G"
    H = "H"
    I = "I"  # noqa: E741 — the API's own name for the mark
    J = "J"
