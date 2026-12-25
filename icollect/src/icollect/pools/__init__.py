"""
Pools
~~~~~
Draw pools: every system-defined, filtered and weighted subset of the
catalog that a draw can roll against.

Built once at startup by `PoolManager.build`, one `PrintPool` per
`PoolDefinition` in `config/pools.yml`.

Layout
------
- `config`  — the loaded YAML: definitions and filters.
- `rates`   — one walk of the catalog, and the rate breakdown it yields.
- `reports` — the plain-text sets/prints tables derived from a walk.
- `pool`    — the rollable end product.
- `builder` / `manager` — assembly, and the only public entry point.

The pipeline is one direction: a walk produces rates, the builder turns
rates into a pool, the reporter turns the same rates into tables. Nothing
downstream reaches back.
"""
from __future__ import annotations

from .errors  import *
from .config  import (
    FilterScope,
    PoolFilter,
    PoolDefinition,
    PoolsConfig,
)
from .rates   import PrintRate, SetRate, WalkResult, RateWalker
from .reports import PoolReporter, PoolReport
from .pool    import PrintPool
from .builder import PoolBuilder
from .manager import PoolManager


__version__ = "2.1.0"

__all__ = (
    # ── Errors ────────────────────────────────────────────────────────────────
    "PoolError",
    "PoolConfigError",
    "DuplicatePoolIDError",
    "EmptyPoolFilterError",
    "PoolFilterOverlapError",
    "EmptyPoolError",
    "UnknownPoolError",
    # ── Config ────────────────────────────────────────────────────────────────
    "FilterScope",
    "PoolFilter",
    "PoolDefinition",
    "PoolsConfig",
    # ── Rates ─────────────────────────────────────────────────────────────────
    "PrintRate",
    "SetRate",
    "WalkResult",
    "RateWalker",
    # ── Reports ───────────────────────────────────────────────────────────────
    "PoolReporter",
    "PoolReport",
    # ── Pools ─────────────────────────────────────────────────────────────────
    "PrintPool",
    "PoolBuilder",
    "PoolManager",
)
