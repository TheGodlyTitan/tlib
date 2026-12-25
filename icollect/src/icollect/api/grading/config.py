from __future__ import annotations
from typing import TYPE_CHECKING

from pydantic import (
    field_validator,
    PositiveInt,
    BaseModel,
    Field,
)

from lib.enums import (
    CardRarity,
    CopyGrade,
    Currency,
)

if TYPE_CHECKING:
    from typing import (
        Mapping,
        Any,
    )


__all__ = (
    "GradingAPIConfig",
    "DurationConfig",
    "GradeWeights",
    "CostConfig",
)


type GradeWeights = dict[CopyGrade, int]
"""Relative weight per grade. Unnormalised; only the ratios matter."""


# Both rarity tables below are sparse with a required default, which is
# `DiscardConfig`'s shape with one difference: discard's resolver
# returns 0 for an unlisted rarity, and a grading cost of zero would
# make 45 of `CardRarity`'s 49 members free to grade. The default is
# required here, so a rarity nobody has priced is still priced.


class CostConfig(BaseModel):
    """
    What a submission costs, by the card's rarity.

    Attributes
    ----------
    currency : `Currency`
        What a submission is paid in. One currency for every rarity.
    default : `PositiveInt`
        What a rarity the table does not list costs.
    by_rarity : `dict[CardRarity, PositiveInt]`
        What each listed rarity costs. Sparse.
    """

    # ── Attributes ────────────────────────────────────────────────────────────

    currency:  Currency
    default:   PositiveInt
    by_rarity: dict[CardRarity, PositiveInt] = Field(default_factory=dict)

    # ── Resolution ────────────────────────────────────────────────────────────

    def resolve(self, rarity: CardRarity, /) -> int:
        """
        Return what grading a card of this rarity costs.

        Returns
        -------
        `int`
            The cost, or `default` for a rarity the table does not
            list. Never zero.
        """
        return self.by_rarity.get(rarity, self.default)


class DurationConfig(BaseModel):
    """
    How long a submission takes, by the card's rarity.

    Attributes
    ----------
    default : `PositiveInt`
        How long a rarity the table does not list takes, in seconds.
    by_rarity : `dict[CardRarity, PositiveInt]`
        How long each listed rarity takes, in seconds. Sparse.
    """

    # ── Attributes ────────────────────────────────────────────────────────────

    default:   PositiveInt
    by_rarity: dict[CardRarity, PositiveInt] = Field(default_factory=dict)

    # ── Resolution ────────────────────────────────────────────────────────────

    def resolve(self, rarity: CardRarity, /) -> int:
        """
        Return how long grading a card of this rarity takes.

        Returns
        -------
        `int`
            The duration in seconds, or `default` for a rarity the
            table does not list. Never zero, so no submission is
            instant.
        """
        return self.by_rarity.get(rarity, self.default)


class GradingAPIConfig(BaseModel):
    """
    The grading rules the API reads.

    Attributes
    ----------
    slots : `PositiveInt`
        How many submissions a player may have live at once. Bounded
        above by Discord's select limit in `ICollectConfig`.
    costs : `CostConfig`
        What a submission costs, by rarity.
    durations : `DurationConfig`
        How long a submission takes, by rarity.
    grades : `GradeWeights`
        Relative weight per grade, never rendered to a player.
    """

    # ── Attributes ────────────────────────────────────────────────────────────

    slots:     PositiveInt
    costs:     CostConfig
    durations: DurationConfig
    grades:    GradeWeights

    # ── Validation ────────────────────────────────────────────────────────────

    @field_validator("grades", mode="before")
    @classmethod
    def resolve_grade_names(cls, value: Any) -> Any:
        """
        Read the weight table's keys as grade names rather than scores.

        `CopyGrade` is a `float` enum, so Pydantic would otherwise
        resolve a key by its score. A key that is already a `CopyGrade`
        or a score passes straight through.

        Raises
        ------
        `ValueError`
            If a key is a string naming no grade.
        """
        if not isinstance(value, dict):
            return value

        resolved: dict[Any, Any] = {}

        for key, weight in value.items():
            if isinstance(key, str):
                try:
                    key = CopyGrade[key.upper()]
                except KeyError:
                    names = ", ".join(
                        grade.name.lower() for grade in CopyGrade
                    )
                    raise ValueError(
                        f"{key!r} is not a grade. Expected one of: {names}",
                    ) from None

            resolved[key] = weight

        return resolved

    @field_validator("grades")
    @classmethod
    def validate_grades(cls, value: Mapping[CopyGrade, int]) -> GradeWeights:
        """
        Ensure the weight table can actually be rolled against.

        `UNGRADED` is refused because the `copies.grade` check rejects
        its value of zero, so a submission that rolled it could never
        be claimed.

        Returns
        -------
        `GradeWeights`
            The table, unchanged, once validated.

        Raises
        ------
        `ValueError`
            If the table is empty, names `UNGRADED`, carries a
            negative weight, or has no positive weight at all.
        """
        if not value:
            raise ValueError("grades needs at least one grade to roll")

        if CopyGrade.UNGRADED in value:
            raise ValueError(
                "grades cannot name ungraded — it is the absence of a "
                "grade, and the copies.grade check rejects its value",
            )

        negative = sorted(
            grade.name.lower()
            for grade, weight in value.items()
            if weight < 0
        )
        if negative:
            names = ", ".join(negative)
            raise ValueError(f"grade weights cannot be negative: {names}")

        if not any(weight > 0 for weight in value.values()):
            raise ValueError(
                "grades needs at least one positive weight, or no grade "
                "can be rolled",
            )

        return dict(value)
