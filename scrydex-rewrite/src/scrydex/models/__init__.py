"""
Pydantic models for everything the Scrydex API returns.

Only the cross-game models are re-exported here; a game's own models
live in ``scrydex.<game>.models``.
"""
from .base import *
from .tcg import *
from .entity import *
from .listing_entity import *
from .product_entity import *
from .expansion_entity import *
from .card_entity import *
from .shared import *
from .card_image import *
from .card_marketplace import *
from .price_trend import *
from .card_price import *
from .card_variant import *
from .grade_count import *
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
