"""Everything Gundam: the client, the models and the vocabulary.

Everything this game owns lives here: ``enums/`` holds the vocabulary,
``models/`` the parsed shapes, ``params.py`` the searchable card parameters,
and ``namespace.py`` and ``client.py`` the calls.

Unlike `scrydex` itself, this package carries the game's own enums,
which mean one thing here and something else in another game.

Examples
--------
```
from scrydex.gundam import GundamClient
```
"""
from .enums import *
from .models import *
from .params import *
from .namespace import *
from .client import *


__all__ = (
    "CardType",
    "Rarity",
    "RarityCode",
    "Variant",
    "Color",
    "Zone",
    "EffectKeyword",
    "EffectTiming",
    "Trait",
    "ExpansionType",
    "LanguageCode",
    "Language",
    "GundamModel",
    "GundamCard",
    "GundamCardParams",
    "GundamCardEffect",
    "GundamCardVariant",
    "GundamExpansion",
    "GundamNamespace",
    "GundamClient",
)
