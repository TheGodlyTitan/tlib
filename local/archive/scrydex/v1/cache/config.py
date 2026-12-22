"""The cache's options. docs/reference/cache.md "Configuration" is their table.

This module imports nothing else from the package, which is what keeps the
edge from :mod:`scrydex.config` — which nests :class:`CacheConfig` — acyclic.
Resolving a configuration touches no disk: :meth:`CacheConfig.database_path`
answers where the database goes, and the backend creates the directory when
it connects.
"""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path

from platformdirs import user_cache_dir
from pydantic import BaseModel, ConfigDict, field_validator

__all__ = ("CacheTier", "CacheConfig")


class CacheTier(StrEnum):
    """Two tiers, and no third.

    The third one was Vision's, and D-13 keeps scaffolding for
    out-of-scope work out of v1.0."""

    LONG = "long"
    SHORT = "short"


class CacheConfig(BaseModel):
    """Where the database lives and how long the short tier keeps a record.

    ``short_ttl`` defaults to one hour: cache.md's own prose is "a price
    changes hourly", and config.md's example file writes 3600. It is an
    assumption, not a measurement.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    path: Path | None = None
    short_ttl: float = 3600.0
    tier_overrides: dict[str, float] = {}

    @field_validator("path")
    @classmethod
    def _absolute(cls, value: Path | None) -> Path | None:
        # Expanded and resolved, and nothing else. No mkdir, no open.
        return None if value is None else value.expanduser().resolve()

    @field_validator("short_ttl")
    @classmethod
    def _positive(cls, value: float) -> float:
        if value <= 0:
            raise ValueError("must be positive")
        return value

    @field_validator("tier_overrides")
    @classmethod
    def _positive_overrides(cls, value: dict[str, float]) -> dict[str, float]:
        for resource, ttl in value.items():
            if ttl <= 0:
                raise ValueError(f"{resource}: must be positive")
        return value

    def database_path(self) -> Path:
        """The database file, resolved on use.

        ``path=None`` means the OS cache directory, answered here rather
        than frozen into a default, so a ``CacheConfig()`` built in a test
        carries no machine-specific path.
        """
        if self.path is not None:
            return self.path
        return Path(user_cache_dir("scrydex", appauthor=False)) / "scrydex.db"
