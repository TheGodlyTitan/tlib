"""A Python SDK for the Scrydex API.

Provides typed models for Scrydex resources and a local SQLite database
that stores API responses and normalised entities, so repeated lookups
are served without spending credits.

Exports every client, the configuration, the whole exception hierarchy,
the storage layer, and the models and enums shared across games. A
game's own models and enums come from its own package, because several
enum names are used by more than one game; ``docs/architecture.md``
records the rule.

Set ``SCRYDEX_API_KEY`` and ``SCRYDEX_TEAM_ID`` in the environment or a
``.env`` file, or pass them to `ScrydexConfig`.

Examples
--------
```
from scrydex import Scrydex

async with Scrydex() as client:
    card = await client.pokemon.get_card("me1-1")
```

One game at a time, from that game's own package:

```
from scrydex.pokemon import PokemonClient, PokemonCard, Rarity

async with PokemonClient() as client:
    card = await client.get_card("me1-1")
```
"""
__title__     = "scrydex.py"
__author__    = "DevTommy"
__license__   = "MIT"
__copyright__ = "Copyright (c) 2026 DevTommy"

# One declaration, read by the package and by the build. The redundant
# alias is the re-export form a type checker and a linter both accept.
from .__about__ import __version__ as __version__


from .errors import *
from .account import AccountUsage, DailyUsage, Feature, Plan
from .config import *
# Named rather than starred: the base, card, expansion and product
# repositories are backend, and a star import would bind them here.
from .storage import (
    ResponseRepository,
    CoverageRepository,
    StorageManager,
    StorageStats,
    PruneReport,
    Migration,
    Coverage,
    ScrydexStorage,
)
from .clients import *
from .utils import setup_logging
from .lib import *
from .models import *  # naming: ignore[VIS010] -- is_tcg_base is backend
from .images import ImageClient
from .api import StoredResponse

# The query surface, bound as a name so `scrydex.query` resolves without
# a second import. Not flattened into this namespace: `contains` and
# `before` are too general a name to spend at the top level.
from . import query

# The event models, bound as a name so `scrydex.events` resolves without
# a second import. Not flattened into this namespace: a handler is typed
# against `scrydex.events.PriceUpdate`, and `Event` is too general a
# name to spend at the top level.
from . import events

# The public game packages, bound as names so `scrydex.pokemon`
# resolves without a second import. Each one owns its game outright:
# enums, models, repository, resources and client.
from . import (
    riftbound,
    one_piece,
    lorcana,
    pokemon,
    gundam,
    mtg,
)

from .riftbound import RiftboundClient
from .one_piece import OnePieceClient
from .lorcana import LorcanaClient
from .pokemon import PokemonClient
from .gundam import GundamClient
from .mtg import MTGClient


__all__ = (
    "setup_logging",
    "ScrydexException",
    "ConfigError",
    "APIError",
    "StorageError",
    "ModelError",
    "LibraryError",
    "NotFoundError",
    "AuthenticationError",
    "AuthorizationError",
    "CreditCapError",
    "ServerError",
    "RateLimitError",
    "PlanAccessError",
    "UnknownPlanError",
    "LocalOnlyError",
    "UnsupportedLanguageError",
    "UnsupportedResourceError",
    "QueryError",
    "StorageRequiredError",
    "StorageMigrationError",
    "ModelValidationError",
    "WebhookError",
    "WebhookSignatureError",
    "ImageError",
    "default_cache_dir",
    "default_cache_db",
    "get_env_fallback",
    "ConfigModel",
    "HTTPConfig",
    "StorageConfig",
    "ImagesConfig",
    "WebhookConfig",
    "ScrydexConfig",
    "Seconds",
    "TTL",
    "Port",
    "URLPath",
    "Migration",
    "ResponseRepository",
    "CoverageRepository",
    "StorageManager",
    "StorageStats",
    "PruneReport",
    "Coverage",
    "ScrydexStorage",
    "StoredResponse",
    "Scrydex",
    "LocalScrydex",
    "ImageClient",
    "ScrydexEnum",
    "StrList",
    "ListOrEmpty",
    "ApiDate",
    "TCG",
    "Feature",
    "Plan",
    "SyncResult",
    "TrendPeriod",
    "PriceType",
    "CardCondition",
    "ProductCondition",
    "LegalityStatus",
    "ImageType",
    "ImageSize",
    "CurrencyCode",
    "GradingCompany",
    "GradeValue",
    "Marketplace",
    "ScrydexModel",
    "TCGModel",
    "EntityModel",
    "CardEntity",
    "ExpansionEntity",
    "ProductEntity",
    "ListingEntity",
    "SharedModel",
    "CardImage",
    "CardMarketplace",
    "PriceTrend",
    "CardPrice",
    "PopulationReport",
    "GradeCount",
    "CardVariant",
    "AccountUsage",
    "DailyUsage",
    "RiftboundClient",
    "OnePieceClient",
    "LorcanaClient",
    "PokemonClient",
    "GundamClient",
    "MTGClient",
    "events",
    "query",
    "riftbound",
    "one_piece",
    "lorcana",
    "pokemon",
    "gundam",
    "mtg",
)
