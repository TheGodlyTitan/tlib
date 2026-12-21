"""The tables that belong to no game, and the entity table shapes.

A game's own repository lives with that game's namespace.
"""
from .base import *
from .expansions import *
from .cards import *
from .products import *
from .responses import *
from .coverage import *


__all__ = (
    "Repository",
    "CardRepository",
    "ExpansionRepository",
    "ProductRepository",
    "ResponseRepository",
    "CoverageRepository",
    "COVERAGE_FLAGS",
)
