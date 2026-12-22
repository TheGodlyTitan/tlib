"""The Pokémon domain's public facade. Re-exports only — no logic.

``from scrydex.pokemon import PokemonCard, CardSupertype`` is the public
path (D-2), and this module is the whole of what provides it: moving
``card.py`` changes nobody's imports, which is the property the facade is
for (D-10).

The names repeat across domains on purpose. ``CardSupertype`` is a Pokémon
type and will be an MTG type, and they are not interchangeable, so a caller
working across domains aliases them:

```python
from scrydex.pokemon import CardSupertype as PokemonSupertype
```

Everything here is a model, an enum or a resource class of this domain, and
``__all__`` is the list: a star import gives the whole domain and nothing
from another. The resource classes are exported because a caller
type-annotating what ``client.pokemon.cards`` is needs the name; they are
not meant to be constructed, since a resource is handed its client's
transport, cache and usage manager rather than building any.
"""

from .enums import (
    CardRarity,
    CardSubtype,
    CardSupertype,
    CardType,
    RegulationMark,
)
from .models import (
    PokemonCard,
    PokemonExpansion,
    PokemonListing,
    PokemonProduct,
)
from .resources import (
    PokemonCardsResource,
    PokemonExpansionsResource,
    PokemonListingsResource,
    PokemonSealedResource,
)

__all__ = (
    # Models
    "PokemonCard",
    "PokemonExpansion",
    "PokemonListing",
    "PokemonProduct",
    # Enums
    "CardRarity",
    "CardSubtype",
    "CardSupertype",
    "CardType",
    "RegulationMark",
    # Resources
    "PokemonCardsResource",
    "PokemonExpansionsResource",
    "PokemonListingsResource",
    "PokemonSealedResource",
)
