from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass, field

if TYPE_CHECKING:
    from lib.types import CurrencyAmounts
    from lib.enums import CardRarity


__all__ = (
    "DatabaseStats",
    "AccountStats",
    "EconomyStats",
    "ContentStats",
    "DrawStats",
)


@dataclass(frozen=True, slots=True)
class DatabaseStats:
    """
    What the database reports about its own storage.

    Only SQLite answers the page figures, through pragmas, so every
    field below the dialect is `None` on any other dialect.

    Attributes
    ----------
    dialect : `str`
        The SQLAlchemy dialect serving the session, e.g. `"sqlite"`.
    size_mb : `float` | `None`
        Bytes the database occupies, from page count times page size.
    page_count : `int` | `None`
        Pages allocated.
    page_size : `int` | `None`
        Bytes per page.
    free_pages : `int` | `None`
        Pages on the freelist, reclaimable by a vacuum.
    journal_mode : `str` | `None`
        The journalling mode in force, e.g. `"wal"`.
    rows : `dict[str, int]`
        Table name to row count, descending by count.
    """

    dialect:      str
    size_mb:      float | None   = None
    page_count:   int | None     = None
    page_size:    int | None     = None
    free_pages:   int | None     = None
    journal_mode: str | None     = None
    rows:         dict[str, int] = field(default_factory=dict)

    @property
    def total_rows(self) -> int:
        """Rows across every table counted."""
        return sum(self.rows.values())


@dataclass(frozen=True, slots=True)
class AccountStats:
    """
    How many player accounts exist, in each of the three states.

    Attributes
    ----------
    players : `int`
        Active player accounts.
    deleted : `int`
        Soft-deleted accounts still inside their restore window.
    banned : `int`
        Bans in force. Counted against the Discord ID, so a banned ID
        with no account row still counts here.
    """

    players: int
    deleted: int
    banned:  int

    @property
    def total(self) -> int:
        """Active and soft-deleted accounts together."""
        return self.players + self.deleted


@dataclass(frozen=True, slots=True)
class EconomyStats:
    """
    Every currency in the game, and how much of it players hold.

    Attributes
    ----------
    circulation : `CurrencyAmounts`
        Total held per currency, across every player. Every currency is
        present, including the ones nobody holds.
    """

    circulation: CurrencyAmounts


@dataclass(frozen=True, slots=True)
class ContentStats:
    """
    The size of the catalog, and how much of it players own.

    Catalog figures come from the in-memory catalog and ownership
    figures from the database, so a mismatch between them means the
    catalog is stale.

    Attributes
    ----------
    catalog_counts : `dict[str, int]`
        Series/expansion/set/card/print totals in the live catalog.
    prints_per_series : `dict[str, int]`
        Series name to how many prints it holds, descending.
    copies : `int`
        Card copies currently owned across every player.
    graded_copies : `int`
        Copies carrying a grade.
    """

    catalog_counts:    dict[str, int]
    prints_per_series: dict[str, int]
    copies:            int
    graded_copies:     int


@dataclass(frozen=True, slots=True)
class DrawStats:
    """
    A snapshot of the draw log, whole and windowed.

    The window is counted in log entries rather than in time, so
    `recent` means "in the last `window` entries", not "today".

    Attributes
    ----------
    total : `int`
        Every draw ever logged.
    recent : `int`
        Draws inside the sampled window.
    window : `int`
        How many log entries the recent figures cover.
    drawers : `int`
        Distinct players who have ever drawn.
    recent_drawers : `int`
        Distinct players who drew inside the window.
    pity_draws : `int`
        Draws inside the window the pity pool produced.
    draws_per_pool : `dict[str, int]`
        Pool id to how many draws came from it, all time.
    top_rarities : `dict[CardRarity, int]`
        Draws inside the window per rarity, descending.
    top_prints : `list[tuple[str, int]]`
        `(print name, draws)` for the most-drawn prints in the window.
    top_expansions : `list[tuple[str, int]]`
        `(expansion name, draws)`, folded up from those prints.
    top_series : `list[tuple[str, int]]`
        `(series name, draws)`, folded up from those prints.
    """

    total:          int
    recent:         int
    window:         int
    drawers:        int
    recent_drawers: int
    pity_draws:     int
    draws_per_pool: dict[str, int]        = field(default_factory=dict)
    top_rarities:   dict[CardRarity, int] = field(default_factory=dict)
    top_prints:     list[tuple[str, int]] = field(default_factory=list)
    top_expansions: list[tuple[str, int]] = field(default_factory=list)
    top_series:     list[tuple[str, int]] = field(default_factory=list)

    @property
    def pity_rate(self) -> float:
        """
        Share of windowed draws the pity pool produced, as a percentage.

        Zero when the window is empty.
        """
        if not self.recent:
            return 0.0
        return self.pity_draws / self.recent * 100

