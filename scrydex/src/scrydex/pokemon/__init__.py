"""Everything Pokemon: the client, the models and the vocabulary.

Everything this namespace owns lives here: ``enums/`` holds the vocabulary,
``models/`` the parsed shapes, ``repository.py`` the listing snapshots,
and ``namespace.py`` and ``client.py`` the calls, with one module per
resource beside them.

A resource class is reached through its own module rather than from
here, a resource being built by its namespace and not part of the surface
this package promises to keep stable.

Unlike `scrydex` itself, this package carries the game's own enums,
which mean one thing here and something else in another game.

Examples
--------
```
from scrydex.pokemon import PokemonClient
```
"""
from .enums import *
from .models import *
from .params import *
from .repository import *
from .namespace import *
from .client import *


__all__ = (
    "Language",
    "LanguageCode",
    "EnergyType",
    "Rarity",
    "RarityCode",
    "RegulationMark",
    "Subtype",
    "Supertype",
    "LegalityFormat",
    "LegalityStatus",
    "Variant",
    "ProductType",
    "ProductCondition",
    "ProductVariant",
    "ListingSource",
    "ListingSort",
    "PokemonModel",
    "PokemonExpansion",
    "PokemonExpansionTranslation",
    "PokemonCard",
    "PokemonCardParams",
    "PokemonCardTranslation",
    "PokemonCardAdditionalNumber",
    "PokemonCardAbility",
    "PokemonCardAttack",
    "PokemonCardModifier",
    "PokemonCardLegality",
    "PokemonCardVariant",
    "PokemonProduct",
    "PokemonProductVariant",
    "PokemonProductPrice",
    "PokemonListing",
    "ListingSnapshot",
    "PokemonRepository",
    "PokemonNamespace",
    "PokemonClient",
)
