from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass
import logging

if TYPE_CHECKING:
    from collections.abc import Sequence
    from .types import TransactionEntry


__all__ = (
    "BufferStats",
    "TransactionBuffer",
)


LOG = logging.getLogger(__name__)


# No entry is written one at a time, so the buffer has to hold a
# backlog big enough to survive a database stall at the rate the game
# generates movements. 100,000 is a hundred seconds of the 1,000 per
# second this is designed for, and about 20 MB of entries.
DEFAULT_MAX_ENTRIES = 100_000


@dataclass(slots=True)
class BufferStats:
    """
    What one buffer has seen since the process started.

    Attributes
    ----------
    buffered : `int`
        Entries accepted.
    dropped : `int`
        Entries discarded because the buffer was full. Anything above
        zero is lost history and means the flush is not keeping up.
    """

    buffered: int = 0
    dropped:  int = 0


class TransactionBuffer:
    """
    Hold transaction entries until a flush writes them in one batch.

    Event-loop confined, and synchronous throughout so that no mutation
    interleaves with another. Bounded by `max_entries`: an overflow
    drops the oldest entries, and whatever is buffered is lost on an
    unclean shutdown, leaving balance changes with no history.
    """

    def __init__(self, *, max_entries: int = DEFAULT_MAX_ENTRIES) -> None:
        self._entries: list[TransactionEntry] = []
        self._max     = max_entries
        self.stats    = BufferStats()

    # ── Configuration ─────────────────────────────────────────────────────────

    def configure(self, *, max_entries: int) -> None:
        """
        Set the memory bound on the live buffer.

        Lowering it below what is buffered drops the oldest entries
        down to the new bound.

        Parameters
        ----------
        max_entries : `int`
            The most entries to hold, clamped to a minimum of one.
        """
        self._max = max(1, max_entries)
        self._enforce_bound()

    # ── Buffering ─────────────────────────────────────────────────────────────

    def add(self, *entries: TransactionEntry) -> None:
        """Buffer entries, in the order given."""
        self._entries.extend(entries)
        self.stats.buffered += len(entries)
        self._enforce_bound()

    def drain(self, *, limit: int | None = None) -> list[TransactionEntry]:
        """
        Remove and return the oldest entries, oldest first.

        Returns
        -------
        `list[TransactionEntry]`
            At most `limit` entries, or everything buffered when
            `limit` is `None`. Empty if nothing is buffered.
        """
        if limit is None or limit >= len(self._entries):
            entries, self._entries = self._entries, []
            return entries

        entries = self._entries[:limit]
        del self._entries[:limit]
        return entries

    def restore(self, entries: Sequence[TransactionEntry]) -> None:
        """Put drained entries back, ahead of anything buffered since."""
        self._entries[:0] = entries
        self._enforce_bound()

    def _enforce_bound(self) -> None:
        """Drop the oldest entries until the buffer is within its bound."""
        excess = len(self._entries) - self._max

        if excess <= 0:
            return

        del self._entries[:excess]
        self.stats.dropped += excess

        LOG.error(
            "Transaction buffer full at %d entries, dropped %d of the "
            "oldest (%d lost in total).",
            self._max,
            excess,
            self.stats.dropped,
        )

    # ── State ─────────────────────────────────────────────────────────────────

    @property
    def pending(self) -> int:
        """How many entries are waiting to be written."""
        return len(self._entries)

    @property
    def max_entries(self) -> int:
        """The most entries the buffer will hold."""
        return self._max

    @property
    def is_empty(self) -> bool:
        """Whether there is nothing to write."""
        return not self._entries

    def clear(self) -> None:
        """
        Forget every entry and every count, as a restart would.

        For tests only: a discarded entry is a `payment_history` row
        that will never exist, against a balance that already moved.
        """
        self._entries.clear()
        self.stats = BufferStats()
