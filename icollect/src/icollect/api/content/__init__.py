"""
Content
~~~~~~~
Both directions of the content pipeline, and the service that fronts
them. `sync/` validates the hand-authored YAML under `data/content/`
and writes it into the database; `catalog/` reads those rows once at
startup into a denormalised snapshot that is then read without
querying.

The one direction holds inside the package. `sync/` writes rows and
reads nothing back, `catalog/` reads rows and writes nothing, so a
sync failure at startup is still recoverable: nothing downstream has
been built yet. `ContentService` reaches both halves and neither half
reaches the other, so the rule survives a member that is not itself a
direction.

A catalog is immutable, but it is not permanent. The admin operations
panel builds a new one and publishes it, so nothing may hold a catalog
of its own: read it off a `ContentService` at the point of use. Pools
are rebuilt with it, because a pool resolves prints against the
catalog it was built from.

`live.py` holds the published catalog and is not re-exported here.
Reaching it is `ContentService`'s job, which is what keeps one way in.

`icollect.pools` type-imports this package from the Data stratum,
which is the one place the project imports upward. All three sites sit
under `TYPE_CHECKING`, so nothing reaches the Service stratum at
runtime.
"""
__version__ = "2.0.0"

from .errors   import *
from .config   import CatalogConfig, ContentConfig
from .query    import CardQuery
from .catalog  import *
from .sync     import *
from .service  import ContentService


__all__ = (
    # Errors
    "ContentError",
    "ContentConfigError",
    "ContentSourceError",
    "SourceNotFoundError",
    "MalformedSourceError",
    "InvalidSourceShapeError",
    "UnsafeSourcePathError",
    "EntityError",
    "EntityValidationError",
    "DuplicateEntityError",
    "UndefinedCardRarityError",
    "ContentSyncError",
    "CatalogBuildError",
    "CatalogIntegrityError",
    "ContentNotFoundError",
    "CategoryNotFoundError",
    "SeriesNotFoundError",
    "ExpansionNotFoundError",
    "CardNotFoundError",
    # Config
    "ContentConfig",
    "SyncConfig",
    "CatalogConfig",
    # Query
    "CardQuery",
    # Sync
    "ContentModel",
    "ContentEntity",
    "RawSeries",
    "RawExpansion",
    "RawSet",
    "RawCard",
    "RawPrint",
    "ContentScope",
    "ContentLoader",
    "Entry",
    "SyncReport",
    "ScopeStats",
    "ContentSync",
    # Catalog
    "Index",
    "SearchIndex",
    "normalise",
    "CardStats",
    "PrintStats",
    "CardCollection",
    "Print",
    "Card",
    "Set",
    "Expansion",
    "Series",
    "Category",
    "Catalog",
    "CatalogBuilder",
    # Service
    "ContentService",
)
