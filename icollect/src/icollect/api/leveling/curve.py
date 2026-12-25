"""
XP Curve
~~~~~~~~
How much XP a level costs, and what a total resolves to. A level is
derived from an XP total on every read and never stored, so the two
cannot drift apart.
"""
from __future__ import annotations


__all__ = (
    "xp_remaining_for_next_level",
    "xp_into_current_level",
    "xp_for_next_level",
    "calculate_level",
    "MAX_LEVEL",
)


MAX_LEVEL: int = 100  # placeholder — set to whatever your actual cap is
"""The highest level attainable; the curve stops here."""


def xp_for_next_level(level: int) -> int:
    """Return the XP required to advance from `level` to `level + 1`."""
    return 5 * (level ** 2) + (50 * level) + 100


def calculate_level(total_xp: int) -> int:
    """
    Resolve a total XP amount to the level it is worth.

    Returns
    -------
    `int`
        The level, from 1 to `MAX_LEVEL`.
    """
    level     = 1
    remaining = total_xp

    while level < MAX_LEVEL:
        required = xp_for_next_level(level)
        if remaining < required:
            break
        remaining -= required
        level += 1

    return level


def xp_into_current_level(total_xp: int) -> int:
    """
    Return the XP accumulated within the player's current level.

    At `MAX_LEVEL` this is everything earned past the cap, since
    there is no next level to spend it on.
    """
    level     = 1
    remaining = total_xp

    while level < MAX_LEVEL:
        required = xp_for_next_level(level)
        if remaining < required:
            return remaining
        remaining -= required
        level += 1

    return remaining  # at MAX_LEVEL, whatever's left over


def xp_remaining_for_next_level(total_xp: int) -> int | None:
    """Return the XP left to the next level, or `None` at `MAX_LEVEL`."""
    level = calculate_level(total_xp)
    if level >= MAX_LEVEL:
        return None

    return xp_for_next_level(level) - xp_into_current_level(total_xp)