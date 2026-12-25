"""A Python SDK for the Scrydex API, rewritten on Endpoint.

Pre-alpha. So far one game has a client, `PokemonClient`. A game's own models
and enums come from its own package, because several enum names are used by
more than one game.
"""
__title__     = "scrydex-rewrite"
__author__    = "DevTommy"
__license__   = "MIT"
__copyright__ = "Copyright (c) 2026 DevTommy"

# One declaration, read by the package and by the build. The redundant
# alias is the re-export form a type checker and a linter both accept.
from .__about__ import __version__ as __version__


from .errors import *
from .account import AccountUsage, DailyUsage, Feature, Plan
from .config import *
from .utils import setup_logging
from .lib import *
from .models import *  # naming: ignore[VIS010] -- is_tcg_base is backend

# The query surface, bound as a name so `scrydex.query` resolves without a
# second import. Not flattened: `contains` and `before` are too general.
from . import query

# The public game packages, bound as names so `scrydex.pokemon`
# resolves without a second import.
from .pokemon import PokemonClient
from . import (
    riftbound,
    one_piece,
    lorcana,
    pokemon,
    gundam,
    mtg,
)


__all__ = (
    "PokemonClient",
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
    "ConnectionFailedError",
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
    "query",
    "riftbound",
    "one_piece",
    "lorcana",
    "pokemon",
    "gundam",
    "mtg",
)
