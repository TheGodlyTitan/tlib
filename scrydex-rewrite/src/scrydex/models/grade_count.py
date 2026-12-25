from __future__ import annotations

from scrydex.lib import GradeValue

from .shared import SharedModel
from .tcg import TCGModel


__all__ = (
    "GradeCount",
)


class GradeCount[D: TCGModel](SharedModel):
    """How many copies of a card hold one grade.

    Attributes
    ----------
    grade : `GradeValue`
        The grade counted.
    count : `int`
        How many graded copies carry it.
    """

    grade: GradeValue
    count: int
