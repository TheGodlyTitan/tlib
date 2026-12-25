from __future__ import annotations
from pathlib import Path

from pydantic import (
    field_validator,
    ConfigDict,
    BaseModel,
    Field,
)

from lib.enums import ContentScope


__all__ = (
    "SyncConfig",
)


class SyncConfig(BaseModel):
    """
    Catalog data sync configuration: YAML card data into the
    database.

    Field names match v1, so an existing `config/api/content.yml`
    loads unchanged under its `sync` key. What differs is the
    handling:

    - Frozen and set-backed, so a loaded config is genuinely
      immutable and hashable rather than merely conventionally so.
    - `extra="forbid"`, so a typo'd key is reported at startup
      instead of being silently ignored.
    - Every field except `source` has a safe default, so a minimal
      config file is enough.
    - Membership lists are stored as `frozenset`s and asked via
      `is_strict` / `is_logged` / `is_excluded`, rather than
      re-scanned as lists at every call site.
    - Existence of `source` is deliberately *not* checked here. A
      config model that touches the filesystem is a config model
      whose validity depends on the working directory; the loader
      checks it at sync time and raises a typed content error.

    Attributes
    ----------
    source : `Path`
        Directory containing catalog YAML source files.
    on_startup : `bool`
        Run a sync during application startup. Defaults to False.
    dry_run : `bool`
        If True, all changes are rolled back after the sync rather
        than committed — validates the whole tree without writing.
    failure_scopes : `frozenset[ContentScope]`
        Scopes that stop the sync on their first failure instead of
        skipping the offending entry. Omitted, null, and empty are
        all treated identically — no scope fails hard by default.
    excluded_series : `frozenset[str]`
        Series IDs to skip entirely, along with everything beneath
        them. Omitted, null, and empty are treated identically.
    log_scopes : `frozenset[ContentScope]`
        Scopes that emit per-entity progress logs. Warnings and
        failures are always logged regardless — v1 gated those too,
        so a set with no cards could vanish without a trace.
    strict_empty : `bool`
        Treat an empty container (a series with no expansions, a set
        with no cards) as a failure rather than a warning. Defaults
        to False.
    max_failures : `int` | `None`
        Abandon the sync once this many non-strict failures have been
        collected. None means no limit.
    """

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )

    # ── Fields ────────────────────────────────────────────────────────────────

    source:          Path
    on_startup:      bool                    = False
    dry_run:         bool                    = False
    failure_scopes:  frozenset[ContentScope] = Field(default_factory=frozenset)
    excluded_series: frozenset[str]          = Field(default_factory=frozenset)
    log_scopes:      frozenset[ContentScope] = Field(default_factory=frozenset)
    strict_empty:    bool                    = False
    max_failures:    int | None              = Field(default=None, ge=1)

    # ── Field Validators ──────────────────────────────────────────────────────

    @field_validator(
        "failure_scopes",
        "excluded_series",
        "log_scopes",
        mode="before",
    )
    @classmethod
    def allow_null_as_empty(cls, value: object) -> object:
        """
        Treat a YAML null for these fields the same as an empty list.

        Parameters
        ----------
        value : `object`
            The raw value provided for the field.

        Returns
        -------
        `object`
            The value unchanged, or an empty list if it was None.
        """
        return [] if value is None else value

    @field_validator("failure_scopes", "log_scopes", mode="before")
    @classmethod
    def parse_scopes(cls, value: object) -> object:
        """
        Parse raw scope names case-insensitively, failing with a
        message that lists the valid scopes.

        Pydantic's own enum coercion would reject `"Card"` with a
        generic "input should be 'card', 'expansion'..." — this
        accepts it and only complains about names that don't exist.

        Parameters
        ----------
        value : `object`
            Raw scope names from the config file.

        Returns
        -------
        `object`
            The parsed scopes, or the value unchanged if it wasn't a
            sequence for `ContentScope.expand` to work on.

        Raises
        ------
        `ValueError`
            If any entry doesn't name a scope.
        """
        if isinstance(value, (list, tuple, set, frozenset)):
            return ContentScope.expand(value)
        return value

    @field_validator("excluded_series", mode="before")
    @classmethod
    def normalise_excluded(cls, value: object) -> object:
        """
        Strip excluded series IDs and reject blank entries.

        Parameters
        ----------
        value : `object`
            The raw excluded series IDs.

        Returns
        -------
        `object`
            Cleaned IDs, or the value unchanged if it wasn't a
            sequence.

        Raises
        ------
        `ValueError`
            If any entry is blank after stripping.
        """
        if not isinstance(value, (list, tuple, set, frozenset)):
            return value

        cleaned: list[str] = []
        for entry in value:
            if not isinstance(entry, str) or not entry.strip():
                raise ValueError(
                    f"excluded_series entries must be non-blank series "
                    f"IDs, got {entry!r}"
                )
            cleaned.append(entry.strip())
        return cleaned

    # ── Queries ───────────────────────────────────────────────────────────────

    def is_strict(self, scope: ContentScope) -> bool:
        """
        Whether a failure in this scope should halt the sync.

        Parameters
        ----------
        scope : `ContentScope`
            The scope to check.

        Returns
        -------
        `bool`
            True if the scope is listed in `failure_scopes`.
        """
        return scope in self.failure_scopes

    def is_logged(self, scope: ContentScope) -> bool:
        """
        Whether this scope emits per-entity progress logs.

        Warnings and failures ignore this — they are always logged.

        Parameters
        ----------
        scope : `ContentScope`
            The scope to check.

        Returns
        -------
        `bool`
            True if the scope is listed in `log_scopes`.
        """
        return scope in self.log_scopes

    def is_excluded(self, series_id: str | None) -> bool:
        """
        Whether a series is excluded from the sync.

        Parameters
        ----------
        series_id : `str` | `None`
            The series ID to check. None is never excluded — an entry
            with no ID is a validation failure, not a skip.

        Returns
        -------
        `bool`
            True if the series ID is listed in `excluded_series`.
        """
        return series_id is not None and series_id in self.excluded_series

    # ── Display ───────────────────────────────────────────────────────────────

    def describe(self) -> str:
        """
        A one-line summary of the settings that change sync
        behaviour, suitable for logging at the start of a run.

        Returns
        -------
        `str`
            The rendered summary.
        """
        parts = [f"source={self.source}"]

        if self.dry_run:
            parts.append("dry_run")
        if self.strict_empty:
            parts.append("strict_empty")
        if self.failure_scopes:
            parts.append(f"strict={[s.value for s in sorted(self.failure_scopes)]}")
        if self.log_scopes:
            parts.append(f"logged={[s.value for s in sorted(self.log_scopes)]}")
        if self.excluded_series:
            parts.append(f"excluded={sorted(self.excluded_series)}")
        if self.max_failures is not None:
            parts.append(f"max_failures={self.max_failures}")

        return ", ".join(parts)
