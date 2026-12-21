"""Everything One Piece: the client, the models and the vocabulary.

Everything this game owns lives here: ``enums/`` holds the vocabulary,
``models/`` the parsed shapes, ``params.py`` the searchable card
parameters, and ``namespace.py`` and ``client.py`` the calls.

Unlike `scrydex` itself, this package carries the game's own enums,
which mean one thing here and something else in another game.

Examples
--------
```
from scrydex.one_piece import OnePieceClient
```
"""
from .enums import *
from .models import *
from .params import *
from .namespace import *
from .client import *


__all__ = (
    "CardType",
    "Attribute",
    "Variant",
    "Rarity",
    "RarityCode",
    "Color",
    "Subtype",
    "Tag",
    "ExpansionType",
    "ProductType",
    "ProductVariant",
    "ProductCondition",
    "LanguageCode",
    "Language",
    "OnePieceModel",
    "OnePieceCard",
    "OnePieceCardParams",
    "OnePieceCardVariant",
    "OnePieceExpansion",
    "OnePieceProduct",
    "OnePieceProductVariant",
    "OnePieceProductPrice",
    "OnePieceNamespace",
    "OnePieceClient",
)
