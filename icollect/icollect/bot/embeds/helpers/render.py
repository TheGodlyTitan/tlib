from __future__ import annotations
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from bot.icons import IconRegistry


__all__ = (
    "progress_bar",
    "text_bar",
    "plural",
)


# Two bars, and which one a screen can afford is arithmetic rather than
# taste. A cell of `progress_bar` is a custom emoji, which costs up to
# 55 characters of a 4,096-character description for one glyph, so a
# ten-cell bar is 550 and eight of them do not fit on a page. A screen
# drawing one bar takes the emoji; a screen drawing a column of them
# takes `text_bar`.

_FULL  = "▰"
_EMPTY = "▱"


def progress_bar(icons: IconRegistry, fraction: float, width: int) -> str:
    """
    Draw a bar `width` cells wide, filled to `fraction`.

    Each cell is a custom emoji named `progress_{state}_{position}` in
    `ui.yml`, three pieces per state so the bar has rounded end caps.
    Redrawing the bar is that file; this function only decides which
    piece goes where. A width of 2 is all caps and no middle, which is
    why `LevelingCogConfig.bar_width` starts there.

    Clamped at both ends, so a fraction outside 0.0-1.0 draws an empty
    or a full bar rather than a bar of the wrong length. Rounding is
    to the nearest cell, which is the point: the bar is specified as
    the only indication of progress a player gets, so it should read
    as an estimate and not as a figure they can decode back into XP.

    Parameters
    ----------
    icons : `IconRegistry`
        The registry the cells are read from.
    fraction : `float`
        How much of the bar to fill, from 0.0 to 1.0.
    width : `int`
        How many cells to draw.

    Returns
    -------
    `str`
        The bar.
    """
    filled = round(min(max(fraction, 0.0), 1.0) * width)
    cells  = ("left", *("mid",) * (width - 2), "right")
    states = ("full",) * filled + ("empty",) * (width - filled)

    return "".join(
        str(icons.get_ui(f"progress_{state}_{cell}"))
        for state, cell in zip(states, cells)
    )


def text_bar(fraction: float, width: int) -> str:
    """
    Draw a bar `width` characters wide, filled to `fraction`.

    One character a cell rather than one emoji, which is what lets a
    page carry a column of bars: see the note above `_FULL`. Takes no
    `IconRegistry`, because there is nothing to resolve.

    Clamped at both ends, so a fraction outside 0.0-1.0 draws an empty
    or a full bar rather than a bar of the wrong length. Rounding is to
    the nearest cell, and a non-zero fraction that rounds to nothing
    still draws one cell: on a bar beside its own percentage, an empty
    bar next to `1%` reads as a bug rather than as a rounding.

    Parameters
    ----------
    fraction : `float`
        How much of the bar to fill, from 0.0 to 1.0.
    width : `int`
        How many characters to draw.

    Returns
    -------
    `str`
        The bar, exactly `width` characters long.
    """
    held   = min(max(fraction, 0.0), 1.0)
    filled = round(held * width)

    if held > 0.0:
        filled = max(filled, 1)

    return _FULL * filled + _EMPTY * (width - filled)


def plural(count: int, singular: str, /) -> str:
    """
    Name a unit, singular or plural, for a count.

    Returns the word alone and not the count with it, because the
    callers interpolate the two separately: one of them formats the
    number with a thousands separator first.

    Parameters
    ----------
    count : `int`
        How many there are.
    singular : `str`
        The singular form. The plural is it plus "s".

    Returns
    -------
    `str`
        The unit, in the form the count calls for.
    """
    return singular if count == 1 else f"{singular}s"
