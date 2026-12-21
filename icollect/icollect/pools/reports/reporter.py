from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass
import logging

from .rows import PrintRateRow, SetRateRow
from .table import render_table

if TYPE_CHECKING:
    from ..config import PoolDefinition
    from ..rates import WalkResult


__all__ = (
    "PoolReport",
    "PoolReporter",
)


LOG = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class PoolReport:
    """
    One pool's rendered sets and prints tables.

    Text rather than files on disk. v2 wrote both to
    `output/pools/<pool_id>/` and handed back the paths, which put the
    report somewhere only whoever has shell access to the host could read
    it — and left an `output/` tree the bot never cleaned up. The one
    caller is the admin panel, which attaches the tables to a message, so
    the text is the useful thing to return.

    Attributes
    ----------
    prints, sets : `str`
        The two rendered tables.
    print_count, set_count : `int`
        Rows in each, excluding headers.
    """

    prints:      str
    sets:        str
    print_count: int
    set_count:   int


class PoolReporter:
    """
    Renders one pool's sets and prints tables from an already-computed
    walk.

    Like `PoolBuilder`, a pure transform over a `WalkResult` — it holds no
    store and never walks. v1's reporter owned a second `RateWalker` and
    re-walked the whole catalog per report, and took a `ReportsConfig` in
    its signature while `PoolManager` handed it the whole `PoolsConfig`, so
    the first `output_dir` read raised `AttributeError` and no report was
    ever actually produced at startup.
    """

    # ── Generation ────────────────────────────────────────────────────────────

    def generate(self, defn: PoolDefinition, result: WalkResult) -> PoolReport:
        """
        Render both tables for one pool.

        Parameters
        ----------
        defn : `PoolDefinition`
            The pool being reported on.
        result : `WalkResult`
            The walk over `defn`, from `RateWalker.walk`.

        Returns
        -------
        `PoolReport`
            The rendered tables, and how many rows each holds.
        """
        counts = result.print_counts()

        print_rows = [PrintRateRow.of(rate) for rate in result.prints]
        # Only sets that contributed something. A set whose every print was
        # excluded has a real rate but no presence in this pool, and listing
        # it implies otherwise.
        set_rows = [
            SetRateRow.of(rate, counts[rate.set_id])
            for rate in result.sets
            if counts.get(rate.set_id)
        ]

        LOG.debug(
            "Generated report for pool %r: %d print(s), %d set(s)",
            defn.id, len(print_rows), len(set_rows),
        )

        return PoolReport(
            prints = render_table(
                PrintRateRow.HEADERS,
                [row.formatted() for row in print_rows],
                PrintRateRow.ALIGNS,
            ),
            sets = render_table(
                SetRateRow.HEADERS,
                [row.formatted() for row in set_rows],
                SetRateRow.ALIGNS,
            ),
            print_count = len(print_rows),
            set_count   = len(set_rows),
        )
