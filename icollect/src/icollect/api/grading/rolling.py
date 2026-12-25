from __future__ import annotations
from typing import TYPE_CHECKING
import random

if TYPE_CHECKING:
    from random import Random
    from lib.enums import CopyGrade
    from .config import GradeWeights


__all__ = (
    "GradeRoller",
)


class GradeRoller:
    """
    Picks a grade against the configured weight curve.

    Attributes
    ----------
    weights : `GradeWeights`
        The curve being rolled against.
    """

    def __init__(
        self,
        weights: GradeWeights,
        *,
        rng:     Random | None = None,
    ) -> None:
        self.weights = dict(weights)
        self._rng    = rng

    # ── Rolling ───────────────────────────────────────────────────────────────

    def roll(self) -> CopyGrade:
        """
        Roll once against the curve.

        Returns
        -------
        `CopyGrade`
            The tier rolled. Never `UNGRADED`: the config refuses it
            as a key, so it cannot be in the table.
        """
        # Read at the point of use rather than captured, which is the
        # injection `Pool.roll` uses: production wants the module's
        # shared instance, and a test or a simulation passes its own
        # seeded `Random` to get a reproducible sequence.
        source = self._rng if self._rng is not None else random
        grades = list(self.weights)

        return source.choices(
            grades,
            weights = [self.weights[grade] for grade in grades],
            k       = 1,
        )[0]
