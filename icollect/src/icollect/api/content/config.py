"""
Config
~~~~~~
`ContentConfig` is the whole package's section, read as
`config.api.content`. Each half's own settings sit beneath it, so a
reader of `config/api/content.yml` sees the same two names the package
is split into.
"""
from __future__ import annotations

from pydantic import (
    BaseModel,
    Field,
)

from .sync import SyncConfig


__all__ = (
    "CatalogConfig",
    "ContentConfig",
)


class CatalogConfig(BaseModel):
    """
    In-memory catalog configuration.

    Attributes
    ----------
    warn_above_mb : `float` | `None`
        Log the size summary at WARNING instead of INFO when the
        catalog exceeds this size, in megabytes. None disables the
        check.
    measure_size : `bool`
        Whether to measure the store's in-memory footprint. The
        measurement walks every nested reference and costs real time on
        a large catalog, so it can be turned off in production once the
        figure is known.
    check_integrity : `bool`
        Whether to run integrity checks over the assembled object graph
        before handing the store back. Named `check_integrity` rather
        than `validate`, which shadows a pydantic `BaseModel` method.
    strict : `bool`
        Whether a failed integrity check raises `CatalogIntegrityError`.
        False logs the problems and returns the store anyway, which is
        useful while a catalog is still being authored.
    """

    warn_above_mb:   float | None = None
    measure_size:    bool = True
    check_integrity: bool = True
    strict:          bool = True


class ContentConfig(BaseModel):
    """
    The content pipeline's configuration, one section per direction.

    Attributes
    ----------
    sync : `SyncConfig`
        What the YAML sync reads, what it logs and what it fails on.
        Required, because `SyncConfig.source` has no default.
    catalog : `CatalogConfig`
        How the catalog is built from the rows the sync wrote. Every
        field defaults, so the key may be left out.
    """

    sync:    SyncConfig
    catalog: CatalogConfig = Field(default_factory=CatalogConfig)
