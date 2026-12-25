from __future__ import annotations
from typing import Any
import random

from pydantic import (
    model_validator,
    BaseModel, 
)


class Range(BaseModel):
    """
    A min/max range that resolves to a random value when rolled.

    Accepts three input forms:
    - A single number — treated as a fixed value (min == max).
    - A two-element list — interpreted as [min, max]. Either element
      may be `null` to mean "no bound in that direction."
    - An object with explicit min/max keys, either of which may be
      `null`.

    A `null` (`None`) min or max means the range is unbounded in that
    direction — `min=None` means no floor, `max=None` means no
    ceiling. A range with both bounds `None` is fully unbounded.

    Bounds may be int or float. If both bounds are ints, `roll()`
    returns an int (via `random.randint`); if either bound is a
    float, `roll()` returns a float (via `random.uniform`).

    Usage
    -----
    ```
    # Fixed value (min == max)
    amount: 5

    # Two-element list [min, max]
    amount: [1, 10]

    # Explicit object form
    amount:
      min: 1
      max: 10
    ```

    Attributes
    ----------
    min : `int | None`
        Minimum value inclusive, or None for no lower bound.
    max : `int | None`
        Maximum value inclusive, or None for no upper bound.
    """

    min: int | float | None
    max: int | float | None

    @model_validator(mode="before")
    @classmethod
    def _parse(cls, value: Any) -> Any:
        """
        Normalize the three accepted YAML input forms into a dict.

        A bare number becomes a fixed {min, max}. A two-element list
        becomes {min: value[0], max: value[1]}. Any other shape
        (e.g. an already-dict-like {min, max} form) is passed through
        unchanged for Pydantic's normal field validation to handle.

        Parameters
        ----------
        value : Any
            The raw value provided for this field, in any of the
            three accepted forms.

        Returns
        -------
        Any
            A dict with "min"/"max" keys, or the original value
            unchanged if it didn't match a recognized shorthand form.
        """
        if isinstance(value, (int, float)):
            return {
                "min": value,
                "max": value,
            }
        if isinstance(value, list) and len(value) == 2:
            return {
                "min": value[0],
                "max": value[1],
            }
        return value

    @classmethod
    def zero(cls) -> Range:
        """
        Construct a fixed Range representing zero.

        Parameters
        ----------
        None

        Returns
        -------
        Range
            A Range with min=0 and max=0.
        """
        return cls(min=0, max=0)

    @property
    def is_fixed(self) -> bool:
        """
        Return True if the range resolves to a single fixed value.

        Parameters
        ----------
        None

        Returns
        -------
        bool
            True if min equals max (and both are set).
        """
        return self.min is not None and self.min == self.max

    @property
    def is_unbounded_below(self) -> bool:
        """
        Return True if there's no lower bound.

        Parameters
        ----------
        None

        Returns
        -------
        bool
            True if min is None.
        """
        return self.min is None

    @property
    def is_unbounded_above(self) -> bool:
        """
        Return True if there's no upper bound.

        Parameters
        ----------
        None

        Returns
        -------
        bool
            True if max is None.
        """
        return self.max is None

    def in_range(self, value: int | float) -> bool:
        """
        Return True if the given value falls within the range.

        An unbounded side always passes on that side.

        Parameters
        ----------
        value : int | float
            The value to test against the range.

        Returns
        -------
        bool
            True if value falls within [min, max] (treating a None
            bound as unbounded on that side).
        """
        if self.min is not None and value < self.min:
            return False
        if self.max is not None and value > self.max:
            return False
        return True

    def roll(self, rng: random.Random | None = None) -> int | float:
        """
        Return a random value within the range, inclusive.

        Returns an int (via `randint`) if both bounds are ints;
        otherwise returns a float (via `uniform`).

        Parameters
        ----------
        rng : `random.Random` | `None`
            Source of randomness. Defaults to the `random` module's
            shared instance, which is what production wants; a caller
            that needs a reproducible sequence — a test, or a reward
            simulation — passes its own seeded `Random`. Matches
            `PrintPool.roll`, so every rollable thing in a draw can be
            driven from one seed.

        Returns
        -------
        int | float
            A random value between min and max, inclusive.

        Raises
        ------
        ValueError
            If either bound is unbounded — a random roll requires
            both a floor and a ceiling to sample between.
        """
        if self.min is None or self.max is None:
            raise ValueError(
                "Cannot roll an unbounded range — both min and max "
                "must be set."
            )
        source = rng if rng is not None else random
        if isinstance(self.min, int) and isinstance(self.max, int):
            return source.randint(self.min, self.max)
        return source.uniform(self.min, self.max)
