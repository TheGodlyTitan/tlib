from __future__ import annotations
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Mapping
    from lib.types import PrintID
    from .pool import PrintPool


__all__ = (
    "PoolMap",
    "PrintOdds",
    "TableRow",
    "TableRows",
    "TableHeaders",
    "TableAligns",
)


# ── Pools ─────────────────────────────────────────────────────────────────────

type PoolMap    = Mapping[str, PrintPool]
type PrintOdds  = Mapping[PrintID, float]


# ── Reports ───────────────────────────────────────────────────────────────────

type TableRow     = list[str]
type TableRows    = list[TableRow]
type TableHeaders = tuple[str, ...]

# Per-column alignment for `render_table`. True right-aligns, which is
# what makes a column of "1 in 4,321.00" odds readable — v1 left-aligned
# every column, so the digits never lined up.
type TableAligns = tuple[bool, ...]
