"""Everything Lorcana: the client, the models and the vocabulary.

Everything this game owns lives here: ``enums/`` holds the vocabulary,
``models/`` the parsed shapes, and ``namespace.py`` and ``client.py``
the calls, with one module per resource beside them.

A resource class is reached through its own module rather than from
here, a resource being built by its namespace and not part of the surface
this package promises to keep stable.

Unlike `scrydex` itself, this package carries the game's own enums,
which mean one thing here and something else in another game.

Examples
--------
```
from scrydex.lorcana import LorcanaClient
```
"""
from .enums import *
from .models import *
from .params import *
from .namespace import *
from .client import *


__all__ = (
    "Supertype",
    "InkType",
    "Subtype",
    "Rarity",
    "Variant",
    "LegalityFormat",
    "LegalityStatus",
    "Language",
    "LanguageCode",
    "ExpansionType",
    "LorcanaModel",
    "LorcanaExpansion",
    "LorcanaCard",
    "LorcanaCardParams",
    "LorcanaCardKeyword",
    "LorcanaCardAbility",
    "LorcanaCardLegality",
    "LorcanaCardVariant",
    "LorcanaNamespace",
    "LorcanaClient",
)
