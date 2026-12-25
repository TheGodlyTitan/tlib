from __future__ import annotations
from typing import TYPE_CHECKING, ClassVar
from dataclasses import dataclass
from abc import ABC, abstractmethod

from .table import format_odds

if TYPE_CHECKING:
    from ..types import TableHeaders, TableAligns, TableRow
    from ..rates import PrintRate, SetRate


__all__ = (
    "PrintRateRow",
    "SetRateRow",
)


class _Row(ABC):
    """
    One report row, and the header it sits under.

    `HEADERS`, `ALIGNS` and `formatted` live on the same class on purpose.
    v1 kept the headers at the reporter's call site and the values here, so
    the two drifted: the prints table shipped with "Rarity" as two
    different columns and the sets table with "Series" as two, and neither
    said which of the four trailing columns were odds.
    """

    HEADERS: ClassVar[TableHeaders]
    ALIGNS:  ClassVar[TableAligns]

    @abstractmethod
    def formatted(self) -> TableRow:
        """Render this row's values as display strings, in header order."""
        ...


@dataclass(frozen=True, slots=True)
class PrintRateRow(_Row):
    """
    One print's report row, kept as raw values until final formatting.

    The three scoped odds answer "how likely is this print *given* that the
    walk already got this far", which is what makes a pull-rate table
    readable — an illustration rare's 1-in-40 within its set matters as
    much as its 1-in-90,000 overall.
    """

    HEADERS: ClassVar[TableHeaders] = (
        "Print ID", "Rarity", "Name",
        "Within Card", "Within Rarity", "Within Set", "Overall",
    )
    ALIGNS: ClassVar[TableAligns] = (
        False, False, False, True, True, True, True,
    )

    print_id:    str
    rarity:      str
    name:        str
    card_rate:   float
    rarity_rate: float
    set_rate:    float
    global_rate: float

    @classmethod
    def of(cls, rate: PrintRate, /) -> PrintRateRow:
        """
        Build a row from one print's rate breakdown.

        Parameters
        ----------
        rate : `PrintRate`
            The print to render.

        Returns
        -------
        `PrintRateRow`
        """
        return cls(
            print_id    = str(rate.print_id),
            rarity      = rate.rarity.label,
            name        = rate.name,
            card_rate   = rate.card_rate,
            rarity_rate = rate.rarity_rate,
            set_rate    = rate.set_rate,
            global_rate = rate.global_rate,
        )

    def formatted(self) -> TableRow:
        return [
            self.print_id,
            self.rarity,
            self.name,
            format_odds(self.card_rate),
            format_odds(self.rarity_rate),
            format_odds(self.set_rate),
            format_odds(self.global_rate),
        ]


@dataclass(frozen=True, slots=True)
class SetRateRow(_Row):
    """
    One set's report row, kept as raw values until final formatting.
    """

    HEADERS: ClassVar[TableHeaders] = (
        "Set ID", "Series", "Name",
        "Within Expansion", "Within Series", "Overall", "Prints",
    )
    ALIGNS: ClassVar[TableAligns] = (
        False, False, False, True, True, True, True,
    )

    set_id:         str
    series_id:      str
    name:           str
    expansion_rate: float
    series_rate:    float
    global_rate:    float
    print_count:    int

    @classmethod
    def of(cls, rate: SetRate, print_count: int, /) -> SetRateRow:
        """
        Build a row from one set's rate breakdown.

        Parameters
        ----------
        rate : `SetRate`
            The set to render.
        print_count : `int`
            How many of the set's prints are eligible for this pool.

        Returns
        -------
        `SetRateRow`
        """
        return cls(
            set_id         = str(rate.set_id),
            series_id      = str(rate.series_id),
            name           = rate.name,
            expansion_rate = rate.expansion_rate,
            series_rate    = rate.series_rate,
            global_rate    = rate.global_rate,
            print_count    = print_count,
        )

    def formatted(self) -> TableRow:
        return [
            self.set_id,
            self.series_id,
            self.name,
            format_odds(self.expansion_rate),
            format_odds(self.series_rate),
            format_odds(self.global_rate),
            str(self.print_count),
        ]
