"""Everything Magic: The Gathering: the models and the vocabulary.

``enums/`` holds the vocabulary, ``models/`` the parsed shapes and
``params.py`` the searchable fields.

Unlike `scrydex` itself, this package carries the game's own enums,
which mean one thing here and something else in another game.
"""
from .enums import *
from .models import *
from .params import *
from .namespace import *
from .client import *


__all__ = (
    "CardType",
    "Supertype",
    "Keyword",
    "Variant",
    "Layout",
    "Rarity",
    "Color",
    "ExpansionType",
    "LanguageCode",
    "Language",
    "MTGModel",
    "MTGCard",
    "MTGCardParams",
    "MTGCardRuling",
    "MTGCardVariant",
    "MTGExpansion",
    "MTGNamespace",
    "MTGClient",
)
