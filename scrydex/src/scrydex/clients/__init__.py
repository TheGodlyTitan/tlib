"""The two whole-account clients.

A game's own client lives with that game. Both clients here import the
six game packages, which is why nothing a namespace inherits from may
live here; ``docs/architecture.md`` records the direction.
"""
from .unified import *
from .local import *


__all__ = (
    "Scrydex",
    "LocalScrydex",
)
