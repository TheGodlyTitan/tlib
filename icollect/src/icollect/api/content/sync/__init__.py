"""
Sync
~~~~
The write half of the content pipeline. Hand-authored YAML under
`data/content/` is validated here and upserted into the database.

One direction: this half writes rows and reads nothing the catalog
built from them. Its errors live in the package root's tree, because
both halves raise from one root.
"""

from lib.enums import ContentScope

from .models import *
from .config import SyncConfig
from .loader import ContentLoader, Entry
from .report import SyncReport, ScopeStats
from .manager import ContentSync


__all__ = (
    # Models
    "ContentModel",
    "ContentEntity",
    "RawSeries",
    "RawExpansion",
    "RawSet",
    "RawCard",
    "RawPrint",
    # Pipeline
    "ContentScope",
    "SyncConfig",
    "ContentLoader",
    "Entry",
    "SyncReport",
    "ScopeStats",
    "ContentSync",
)
