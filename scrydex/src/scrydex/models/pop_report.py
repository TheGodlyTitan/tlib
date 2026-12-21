from __future__ import annotations

from scrydex.lib import (
    GradingCompany,
    GradeValue,
)

from .tcg import TCGModel
from .shared import SharedModel


__all__ = (
    "GradeCount",
    "PopulationReport",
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


class PopulationReport[D: TCGModel](SharedModel):
    """How many copies of a card one grading company has graded.

    Attributes
    ----------
    total : `int`
        How many copies the company has graded in all.
    grade_total : `int`
        How many hold a whole-number grade.
    qualified_grade_total : `int`
        How many hold a qualified grade.
    half_grade_total : `int`
        How many hold a half grade.
    grades : `list[GradeCount]`
        The count per grade, scoped to this report's own game.
    external_id : `str`
        The company's own identifier for the card.
    """

    company:               GradingCompany
    total:                 int
    grade_total:           int
    qualified_grade_total: int
    half_grade_total:      int
    grades:                list[GradeCount[D]]
    external_id:           str
