from __future__ import annotations

from enum import Enum


class CopyGrade(float, Enum):
    """
    Represents the condition grade of a card instance.

    Assigned during the grading process and stored as a float in the
    database. Hidden from the player until the card has been
    officially graded.

    Values range from 1.0 (Poor) to 10.0 (Pristine), following
    standard card grading conventions.

    Attributes
    ----------
    UNGRADED : `float`
        0.0 — Same as "None", card has not recieved a score 
    POOR : `float`
        1.0 — Heavily damaged, major defects.
    FAIR : `float`
        2.0 — Significant wear, multiple defects.
    GOOD : `float`
        3.0 — Noticeable wear, moderate defects.
    VERY_GOOD : `float`
        4.0 — Some wear, minor defects.
    FINE : `float`
        5.0 — Light wear, small defects.
    FINE_PLUS : `float`
        6.0 — Minimal wear, very minor defects.
    NEAR_EXCELLENT : `float`
        7.0 — Slight wear, barely noticeable defects.
    EXCELLENT : `float`
        7.5 — Minor imperfections only.
    EXCELLENT_PLUS : `float`
        8.0 — Nearly perfect, very slight imperfections.
    NEAR_MINT : `float`
        8.5 — Almost perfect, tiny imperfections.
    MINT : `float`
        9.0 — Near perfect condition.
    GEM_MINT : `float`
        9.5 — Virtually perfect.
    PRISTINE : `float`
        10.0 — Absolutely perfect in every way.
    """

    UNGRADED       = 0.0
    POOR           = 1.0
    FAIR           = 2.0
    GOOD           = 3.0
    VERY_GOOD      = 4.0
    FINE           = 5.0
    FINE_PLUS      = 6.0
    NEAR_EXCELLENT = 7.0
    EXCELLENT      = 7.5
    EXCELLENT_PLUS = 8.0
    NEAR_MINT      = 8.5
    MINT           = 9.0
    GEM_MINT       = 9.5
    PRISTINE       = 10.0

    @property
    def label(self) -> str:
        """
        Human-readable display label.

        Parameters
        ----------
        None

        Returns
        -------
        str
            The override label if defined for this member, otherwise
            the enum name with underscores replaced by spaces and
            title-cased.
        """
        return _LABELS.get(self, self.name.replace("_", " ").title())

    @property
    def short(self) -> str:
        """
        Short grade label.

        Parameters
        ----------
        None

        Returns
        -------
        str
            The short display code for this grade (e.g. "NM", "GEM").
        """
        return _SHORT_LABELS[self]

    
_LABELS: dict[CopyGrade, str] = {
    CopyGrade.EXCELLENT_PLUS: "Excellent+",
    CopyGrade.FINE_PLUS: "Fine+"
}

_SHORT_LABELS: dict[CopyGrade, str] = {
    CopyGrade.UNGRADED:       "NG",
    CopyGrade.POOR:           "PR",
    CopyGrade.FAIR:           "FR",
    CopyGrade.GOOD:           "GD",
    CopyGrade.VERY_GOOD:      "VG",
    CopyGrade.FINE:           "FN",
    CopyGrade.FINE_PLUS:      "FN+",
    CopyGrade.NEAR_EXCELLENT: "NE",
    CopyGrade.EXCELLENT:      "EX",
    CopyGrade.EXCELLENT_PLUS: "EX+",
    CopyGrade.NEAR_MINT:      "NM",
    CopyGrade.MINT:           "MT",
    CopyGrade.GEM_MINT:       "GEM",
    CopyGrade.PRISTINE:       "PST",
}