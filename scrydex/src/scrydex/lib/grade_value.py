from __future__ import annotations

from .enums import ScrydexEnum


__all__ = (
    "GradeValue",
)


class GradeValue(ScrydexEnum):
    """A grade a grading company awarded, as the API spells it."""

    AUTHENTIC = "Authentic"

    GRADE_1   = "1"
    GRADE_1_5 = "1.5"
    GRADE_1Q  = "1Q"

    GRADE_2   = "2"
    GRADE_2_5 = "2.5"
    GRADE_2Q  = "2Q"

    GRADE_3   = "3"
    GRADE_3_5 = "3.5"
    GRADE_3Q  = "3Q"

    GRADE_4   = "4"
    GRADE_4_5 = "4.5"
    GRADE_4Q  = "4Q"

    GRADE_5   = "5"
    GRADE_5_5 = "5.5"
    GRADE_5Q  = "5Q"

    GRADE_6   = "6"
    GRADE_6_5 = "6.5"
    GRADE_6Q  = "6Q"

    GRADE_7   = "7"
    GRADE_7_5 = "7.5"
    GRADE_7Q  = "7Q"

    GRADE_8   = "8"
    GRADE_8_5 = "8.5"
    GRADE_8Q  = "8Q"

    GRADE_9   = "9"
    GRADE_9_5 = "9.5"
    GRADE_9Q  = "9Q"
    GRADE_G9  = "g9"

    GRADE_10  = "10"
    GRADE_G10 = "g10"

    @classmethod
    def _missing_(cls, value: object) -> GradeValue | None:
        """Resolve spellings of the authentic grade, or return `None`."""
        if isinstance(value, str) and value.lower() == "auth":
            return cls.AUTHENTIC

        if isinstance(value, str) and value.upper() == "AUTHENTIC":
            return cls.AUTHENTIC

        return None
