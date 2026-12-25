from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass

if TYPE_CHECKING:
    from api.content import (
        Expansion,
        Series,
        Print,
    )


__all__ = (
    "BinderScope",
)


@dataclass(frozen=True, slots=True)
class BinderScope:
    """
    How much of a collection the binder table is showing.

    What is left of the series to expansion walk. The hierarchy used to
    be two pages a player crossed before seeing a card; it is this
    value now, set by one select beside a table that is on screen the
    whole time. Unset shows everything, a series narrows to that
    series, and an expansion narrows within it.

    Frozen and replaced rather than mutated, the way `CatalogOptions`
    is: the view swaps in a new scope on a pick, so nothing can narrow
    a page that is half rendered.

    An expansion carries its series
    -------------------------------
    Both fields are set when the scope names an expansion, so the
    select can offer the series it sits under as the way back up one
    level without reading the catalog again.

    Attributes
    ----------
    series : `Series` | `None`
        The series being shown, or None for the whole collection.
    expansion : `Expansion` | `None`
        The expansion being shown, within `series`. None shows every
        expansion of the series.
    """

    series:    Series | None    = None
    expansion: Expansion | None = None

    # ── Reads ─────────────────────────────────────────────────────────────────

    @property
    def is_all(self) -> bool:
        """Whether the whole collection is in scope."""
        return self.series is None

    @property
    def label(self) -> str:
        """What the scope is called, for a header or an option."""
        if self.expansion is not None:
            return self.expansion.name
        if self.series is not None:
            return self.series.name
        return "All copies"

    @property
    def key(self) -> str:
        """
        A string identifying this scope, for a select option's value.

        Prefixed by level, because a series and an expansion can share
        an ID in principle and the value is what comes back on a pick.
        """
        if self.expansion is not None:
            return f"expansion:{self.expansion.id}"
        if self.series is not None:
            return f"series:{self.series.id}"
        return "all"

    # ── Filtering ─────────────────────────────────────────────────────────────

    def admits(self, print_: Print, /) -> bool:
        """
        Whether a copy of this print falls inside the scope.

        Takes the print rather than the holding, so this stays a value
        with no edge back to `icollect.api`. A print already knows
        every ancestor above it, so both tests are one pointer hop.

        Parameters
        ----------
        print_ : `Print`
            The print to test.

        Returns
        -------
        `bool`
            True when the print sits under the scope, or the scope is
            the whole collection.
        """
        if self.expansion is not None:
            return print_.expansion_id == self.expansion.id
        if self.series is not None:
            return print_.series_id == self.series.id
        return True
