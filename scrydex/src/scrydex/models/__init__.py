"""
Pydantic models for everything the Scrydex API returns.

Only the cross-game models are re-exported here; a game's own models
live in ``scrydex.<game>.models``. ``docs/architecture.md`` records
the rule.
"""
from .base import *
from .tcg import *
from .entity import *
from .shared import *
from .card_image import *
from .card_marketplace import *
from .price_trend import *
from .card_price import *
from .card_variant import *
from .pop_report import *

__all__ = (
    "ScrydexModel",
    "TCGModel",
    "is_tcg_base",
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
)
