"""
Economy
~~~~~~~
Every movement of currency in the game, recorded as `payment_history`
rows and buffered so a batch of movements costs one insert.

Reads `icollect.database` and nothing else. The job that drains the
buffer is `api.maintenance.TransactionFlushJob`.
"""
from __future__ import annotations

from .config  import EconomyConfig
from .types   import TransactionEntry
from .buffer  import (
    DEFAULT_MAX_ENTRIES,
    TransactionBuffer,
    BufferStats,
)
from .service import TransactionService


__version__ = "1.0.0"
__all__ = (
    "EconomyConfig",
    "TransactionEntry",
    "TransactionBuffer",
    "BufferStats",
    "TransactionService",
    "transaction_buffer",
    "configure_buffer",
)


# ── Shared State ──────────────────────────────────────────────────────────────

_BUFFER = TransactionBuffer()


def transaction_buffer() -> TransactionBuffer:
    """
    Return the transaction buffer this process shares.

    Every `TransactionService` appends to this one unless handed
    another. Usable before config has been read.
    """
    return _BUFFER


def configure_buffer(*, max_entries: int) -> TransactionBuffer:
    """
    Bound the shared buffer, and return it.

    Configured in place rather than replaced, so entries buffered
    before startup reached this point survive.

    Parameters
    ----------
    max_entries : `int`
        How many entries the buffer holds before it drops the oldest.
    """
    _BUFFER.configure(max_entries=max_entries)
    return _BUFFER
