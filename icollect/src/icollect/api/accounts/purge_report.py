from __future__ import annotations
from dataclasses import (
    dataclass,
    field,
)


__all__ = (
    "PurgeReport",
)


@dataclass(slots=True)
class PurgeReport:
    """
    What one retention sweep did.

    The sweep purges each account in its own session and continues
    past a failure, so a report is routinely partial.

    Attributes
    ----------
    eligible : `int`
        Accounts past their retention window at the start of the sweep,
        before `batch_size` capped anything.
    attempted : `int`
        Accounts this sweep actually tried to purge — `eligible` capped by
        `batch_size`.
    purged : `int`
        Accounts permanently removed. Zero on a dry run.
    failed : `list[int]`
        IDs whose purge raised, so those accounts can be revisited.
    abandoned : `bool`
        Whether the sweep stopped early on hitting `max_failures`, leaving
        attempted accounts untouched.
    dry_run : `bool`
        Whether this was a rehearsal, purging nothing and reporting the
        batch it would have purged as `attempted`.
    """

    eligible:  int  = 0
    attempted: int  = 0
    purged:    int  = 0
    failed:    list[int] = field(default_factory=list)
    abandoned: bool = False
    dry_run:   bool = False

    # ── Derived ───────────────────────────────────────────────────────────────

    @property
    def failure_count(self) -> int:
        """How many purges raised."""
        return len(self.failed)

    @property
    def remaining(self) -> int:
        """
        Eligible accounts this sweep did not purge — the work the next
        sweep inherits, cap and failures included.
        """
        return self.eligible - self.purged

    @property
    def is_clean(self) -> bool:
        """Whether every account the sweep attempted was purged."""
        return not self.failed and not self.abandoned

    @property
    def is_empty(self) -> bool:
        """Whether there was nothing to do."""
        return self.eligible == 0
