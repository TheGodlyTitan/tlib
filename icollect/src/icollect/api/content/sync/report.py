from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass, field

from lib.enums import ContentScope

if TYPE_CHECKING:
    from ..errors import EntityError


__all__ = (
    "ScopeStats",
    "SyncReport",
)


@dataclass(slots=True)
class ScopeStats:
    """
    Per-scope tally for one sync run.

    Attributes
    ----------
    created : `int`
        Entities inserted for the first time.
    updated : `int`
        Existing entities whose row was refreshed.
    skipped : `int`
        Entities deliberately passed over — an excluded series, or a
        child of something that failed.
    failed : `int`
        Entities that failed validation or a consistency check.
    """

    created: int = 0
    updated: int = 0
    skipped: int = 0
    failed:  int = 0

    @property
    def synced(self) -> int:
        """
        Entities written to the database.

        Returns
        -------
        `int`
            Created plus updated.
        """
        return self.created + self.updated

    @property
    def seen(self) -> int:
        """
        Entities encountered in the source tree.

        Returns
        -------
        `int`
            Every entity, whatever became of it.
        """
        return self.synced + self.skipped + self.failed

    def __str__(self) -> str:
        parts = [f"{self.created} new", f"{self.updated} updated"]
        if self.skipped:
            parts.append(f"{self.skipped} skipped")
        if self.failed:
            parts.append(f"{self.failed} failed")
        return ", ".join(parts)


@dataclass(slots=True)
class SyncReport:
    """
    The outcome of one sync run.

    v1's `sync()` returned None and left no trace of what it did —
    a run that skipped a thousand cards looked exactly like a clean
    one. This is what `sync()` hands back instead: a per-scope tally,
    every failure it collected, and every unknown YAML key it saw.

    Attributes
    ----------
    stats : `dict[ContentScope, ScopeStats]`
        Tallies, one per scope.
    failures : `list[EntityError]`
        Every failure collected, in the order hit.
    warnings : `list[str]`
        Non-fatal oddities worth a look — empty containers, keys the
        models don't recognise.
    committed : `bool`
        Whether the transaction was committed. False after a dry run
        or a rollback.
    dry_run : `bool`
        Whether this run was a dry run.
    """

    stats:     dict[ContentScope, ScopeStats] = field(
        default_factory=lambda: {scope: ScopeStats() for scope in ContentScope}
    )
    failures:  list[EntityError] = field(default_factory=list)
    warnings:  list[str]         = field(default_factory=list)
    committed: bool              = False
    dry_run:   bool              = False

    # ── Recording ─────────────────────────────────────────────────────────────

    def created(self, scope: ContentScope, count: int = 1) -> None:
        """
        Record newly inserted entities.

        Parameters
        ----------
        scope : `ContentScope`
            The scope written to.
        count : `int`
            How many rows were inserted.
        """
        self.stats[scope].created += count

    def updated(self, scope: ContentScope, count: int = 1) -> None:
        """
        Record refreshed entities.

        Parameters
        ----------
        scope : `ContentScope`
            The scope written to.
        count : `int`
            How many rows were updated.
        """
        self.stats[scope].updated += count

    def skipped(self, scope: ContentScope, count: int = 1) -> None:
        """
        Record entities passed over without being written.

        Parameters
        ----------
        scope : `ContentScope`
            The scope skipped.
        count : `int`
            How many entities were skipped.
        """
        self.stats[scope].skipped += count

    def failed(self, error: EntityError) -> None:
        """
        Record a failure against its own scope.

        Parameters
        ----------
        error : `EntityError`
            The failure, which carries the scope it belongs to.
        """
        self.stats[error.scope].failed += 1
        self.failures.append(error)

    def warn(self, message: str) -> None:
        """
        Record a non-fatal oddity.

        Parameters
        ----------
        message : `str`
            The warning text.
        """
        self.warnings.append(message)

    # ── Queries ───────────────────────────────────────────────────────────────

    @property
    def ok(self) -> bool:
        """
        Whether the run completed without a single failure.

        Returns
        -------
        `bool`
            True if nothing failed.
        """
        return not self.failures

    @property
    def failure_count(self) -> int:
        """
        How many failures were collected.

        Returns
        -------
        `int`
            The number of failures.
        """
        return len(self.failures)

    @property
    def total_synced(self) -> int:
        """
        How many rows were written across every scope.

        Returns
        -------
        `int`
            Created plus updated, summed over all scopes.
        """
        return sum(stats.synced for stats in self.stats.values())

    def raise_for_failures(self) -> None:
        """
        Raise if the run collected any failures.

        `sync` deliberately returns rather than raising, so a caller
        that wants a partial catalogue can take one. Call this to opt
        into the stricter reading — the good data is already
        committed either way.

        Raises
        ------
        `ContentSyncError`
            If any failure was collected.
        """
        from ..errors import ContentSyncError

        if self.failures:
            raise ContentSyncError(self.failures)

    def failures_in(self, scope: ContentScope) -> list[EntityError]:
        """
        Every failure belonging to one scope.

        Parameters
        ----------
        scope : `ContentScope`
            The scope to filter by.

        Returns
        -------
        `list[EntityError]`
            The matching failures, in the order hit.
        """
        return [f for f in self.failures if f.scope is scope]

    # ── Display ───────────────────────────────────────────────────────────────

    def summary(self) -> str:
        """
        A one-line summary of the run, suitable for a log record.

        Returns
        -------
        `str`
            The rendered summary.
        """
        counts = ", ".join(
            f"{scope.plural.lower()} {stats.synced}"
            for scope, stats in self.stats.items()
            if stats.seen
        ) or "nothing found"

        state = "rolled back (dry run)" if self.dry_run else (
            "committed" if self.committed else "rolled back"
        )
        tail = f", {self.failure_count} failure(s)" if self.failures else ""

        return f"{counts} — {state}{tail}"

    def render(self) -> str:
        """
        A multi-line breakdown of the run, for a console or a report.

        Returns
        -------
        `str`
            The rendered table, failures, and warnings.
        """
        lines = ["Content sync report", "-" * 60]

        for scope, stats in self.stats.items():
            if stats.seen:
                lines.append(f"  {scope.plural:<12} {stats}")

        if self.warnings:
            lines.append(f"\nWarnings ({len(self.warnings)}):")
            lines.extend(f"  - {w}" for w in self.warnings)

        if self.failures:
            lines.append(f"\nFailures ({len(self.failures)}):")
            lines.extend(f"  - {f}" for f in self.failures)

        lines.append("-" * 60)
        lines.append(self.summary())

        return "\n".join(lines)
