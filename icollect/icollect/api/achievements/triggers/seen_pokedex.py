from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    Annotated,
    Literal,
    Any,
)

from pydantic import (
    model_validator,
    ConfigDict,
    BaseModel,
    Field,
)

from ..comparison import MatchComparison

if TYPE_CHECKING:
    from ..types import AchievementProgress


__all__ = (
    "SeenPokedexTrigger",
)


class SeenPokedexTrigger(BaseModel):
    """
    Earned on the Pokédex numbers a player has drawn a card of.

    The one family a counter cannot carry: "all of Generation I" is
    set coverage rather than a total, so it stays a read of what the
    player has actually seen.

    A definition writes either `numbers: [1, 4, 7]` or
    `range: [1, 151]`, and exactly one of the two. Both land in
    `numbers`, so everything downstream has one field to read.

    Attributes
    ----------
    method : `Literal["seen_pokedex"]`
        Picks this model out of the trigger union.
    comparison : `MatchComparison`
        ALL requires every number to have been seen; ANY requires one.
    numbers : `frozenset[int]`
        The Pokédex numbers looked for, each at least 1. Never empty.
    """

    model_config = ConfigDict(extra="forbid")

    method:     Literal["seen_pokedex"]
    comparison: MatchComparison
    numbers:    frozenset[Annotated[int, Field(ge=1)]] = Field(min_length=1)

    # ── Evaluation ────────────────────────────────────────────────────────────

    def evaluate(self, progress: AchievementProgress, /) -> bool:
        """
        Return whether the player has drawn enough of these Pokémon.

        Parameters
        ----------
        progress : `AchievementProgress`
            The player's standing. Its `seen` covers at least the
            numbers this definition asks about.

        Returns
        -------
        `bool`
            True when the achievement has been earned.
        """
        return self.comparison.compare(
            number in progress.seen for number in self.numbers
        )

    # ── Validation ────────────────────────────────────────────────────────────

    @model_validator(mode="before")
    @classmethod
    def _expand_range(cls, value: Any) -> Any:
        """
        Rewrite a `range: [start, end]` pair into `numbers`.

        Anything that is not a mapping carrying `range` passes through
        for the normal field rules to judge.
        """
        if not isinstance(value, dict) or "range" not in value:
            return value

        if value.get("numbers") is not None:
            raise ValueError(
                "Write either 'numbers' or 'range', never both.",
            )

        match value["range"]:
            case [int(start), int(end)] if 1 <= start <= end:
                pass
            case bounds:
                raise ValueError(
                    f"'range' must be an inclusive [start, end] pair "
                    f"running from 1 upwards, not {bounds!r}.",
                )

        expanded = {key: held for key, held in value.items() if key != "range"}
        expanded["numbers"] = range(start, end + 1)
        return expanded
