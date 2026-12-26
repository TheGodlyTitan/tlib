"""One class for each kind of row, holding every query on it.

A repository takes its game's models from its caller and imports none.
"""
from .repository import *
from .entity_repository import *
from .expansion_repository import *
from .product_repository import *
from .card_repository import *
from .response_repository import *
from .coverage_repository import *
from .mark_repository import *


__all__ = (
    "Repository",
    "database_errors",
    "EntityRepository",
    "oldest_fresh",
    "ExpansionRepository",
    "ProductRepository",
    "CardRepository",
    "ResponseRepository",
    "CoverageRepository",
    "MarkRepository",
)
