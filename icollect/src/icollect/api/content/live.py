"""
Live
~~~~
The catalog this process serves, and the one way to replace it.

A catalog is immutable, so a rebuild replaces this module's one name
rather than mutating what it holds. Read the catalog at the point of
use: a caller that captured it keeps serving the one the rebuild
retired.

`live_catalog` stays inside `api/content/`. Everything above it reads
the snapshot through a `ContentService`, so there is one way in.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .catalog import Catalog


__all__ = (
    "publish_catalog",
    "live_catalog",
)


# ── Shared State ──────────────────────────────────────────────────────────────

_CATALOG: Catalog | None = None


def live_catalog() -> Catalog:
    """
    Return the catalog this process serves.

    `None` until something publishes. Startup publishes before the API
    exists, so no reader meets that state.
    """
    return _CATALOG


def publish_catalog(catalog: Catalog, /) -> None:
    """
    Make this catalog the one `live_catalog` returns from now on.

    For `__main__.startup` and `iCollectAPI.rebuild_catalog` only. Both
    have built everything that resolves against the new catalog before
    they publish, so a failed pool build leaves the previous pair
    serving.

    Parameters
    ----------
    catalog : `Catalog`
        The catalog every read goes through from here on.
    """
    global _CATALOG
    _CATALOG = catalog
