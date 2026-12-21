# Architecture

Owns the package tree, the import rules between its parts, and the public
import surface. What each part does is owned by its own reference document.

## Strata

Five strata. Each imports only from the ones below it.

| Stratum | Directories | Holds |
|---|---|---|
| Surface | `clients/` | The two clients that hold every game namespace at once |
| Game | `pokemon/`, `mtg/`, `lorcana/`, `gundam/`, `one_piece/`, `riftbound/` | One game's enums, models, namespace and client; `pokemon/` alone also has a `repository.py` |
| Shared | `core/` | Everything a game namespace inherits from |
| Runtime | `storage/` | What the account has already paid for |
| Transport | `api/` | The metered API's `httpx.AsyncClient`, its headers and its status mapping |

`errors.py`, `config/`, `lib/`, `utils/`, `models/`, `query/`,
`account/`, `events/` and `images.py` are beside the strata, not in them,
and every stratum may reach them. `errors.py` imports nothing from the
project at runtime, so any stratum may raise from it. `query/` has to hold
the direction in both senses: a game's card model imports it, so it may
import no game namespace — see
[queries.md](queries.md). `images.py` reaches back the least of any of
them: it imports `config/`, `lib/` and `errors.py`, it imports no game
namespace and no model, and the only things that import it are
`core/client.py` and the root facade — see
[images.md](images.md).

**The direction runs one way.**

```text
clients/  ->  pokemon/ ... mtg/  ->  core/  ->  api/, storage/, config/, lib/, query/
```

The rule that keeps it that way: **no package a game namespace imports may
import a game namespace.** `clients/` imports all six game packages, so
nothing a game namespace inherits from may live there; that is what `core/`
is for, and it is why `BaseClient` and `TCGClient` are below the game
namespaces rather than beside
`Scrydex` — `scrydex/pokemon/client.py` inherits the second of them.

`clients/` composes the six game namespaces behind a single interface.
Only the root facade imports these clients. Shared code stays independent
of game packages. This rule applies at runtime, so imports guarded by
`TYPE_CHECKING` are exempt. [The surface tests](../tests/unit/test_surface.py)
check these dependencies and the temporary vision exception below.

The rule exists to keep one thing true: a resource cannot reach around the
runtime to the transport. If it could, the local database would become
optional in practice, and the SDK would lose the feature that justifies it.
Only `Namespace._request` reaches the metered API, and it looks in storage
before it sends. `images.py` holds the one other `httpx.AsyncClient`, for
unmetered image downloads. No other module may import `httpx`.

The carve-out is narrow on purpose. It is not a resource reaching past the
runtime: image bytes cost no credits, are served from another host, and are
in no table in `scrydex.db`, so there is nothing here to reach around. What
the rule protects is the credit ledger, and images are not on it.

## Tree

```text
scrydex.py/
├── LICENSE
├── pyproject.toml
├── __main__.py              # the live-credit entry point; spends money
├── docs/
├── examples/
├── scripts/
├── tests/
└── src/
    └── scrydex/
        ├── __init__.py      # Scrydex, LocalScrydex, the six game clients
        ├── __about__.py     # __version__, the one declaration
        ├── errors.py
        ├── images.py        # ImageClient, the cache paths, the prune
        ├── py.typed
        │
        ├── clients/
        │   ├── unified.py   # Scrydex
        │   └── local.py     # LocalScrydex
        │
        ├── core/            # what a game namespace inherits from
        │   ├── client.py    # BaseClient, TCGClient, NamespaceHost
        │   ├── namespace.py # Namespace
        │   ├── resource.py  # BaseResource, ExpansionScopedResource
        │   ├── cards.py     # CardsResource
        │   ├── expansions.py
        │   └── products.py  # ProductsResource
        │
        ├── pokemon/         # and mtg/, lorcana/, gundam/, one_piece/, riftbound/
        │   ├── __init__.py  # the facade, re-exports only
        │   ├── client.py    # PokemonClient
        │   ├── namespace.py # PokemonNamespace
        │   ├── params.py    # the card's searchable parameters
        │   ├── listings.py  # Pokemon alone; the API serves it for no other
        │   ├── repository.py
        │   ├── enums/       # one module per enum
        │   └── models/
        │
        ├── storage/
        │   ├── storage.py       # ScrydexStorage
        │   ├── manager.py       # StorageManager: client.storage
        │   ├── repositories/    # includes.py, fresh_filter in base.py, repository classes
        │   └── schema/          # one .sql per table group
        │
        ├── api/
        │   ├── http.py      # the headers are four lines; no auth.py
        │   ├── response.py
        │   └── utils.py
        │
        ├── query/           # SearchQuery, SearchResults, the helpers
        ├── config/          # ScrydexConfig, one per section
        ├── account/         # Feature, Plan, AccountUsage, DailyUsage
        ├── events/          # Event, EventDispatcher, WebhookReceiver
        ├── models/          # model hierarchy and concrete shared models
        ├── lib/             # ScrydexEnum, shared enums, aliases, SyncResult
        ├── utils/           # datetime, logging, validation
        └── vision.py        # response models and VisionSupertype
```

Each concrete shared model in `models/` derives from `SharedModel` and
takes a first type parameter bounded by `TCGModel`. The hierarchy exports
are exempt. A model whose shape varies by game belongs in that game's
package. See [models.md](models.md).

Shared enums live directly in `lib/`. Pokémon and Lorcana re-export
`LegalityStatus` and keep separate `LegalityFormat` enums. Pokémon and
One Piece re-export `ProductCondition`.

`scrydex.vision` provides response models without a client or a promised
root export. Its `VisionSupertype` union temporarily imports exactly
`lorcana`, `mtg`, `pokemon` and `riftbound` at runtime. This exception
remains open until a vision client can own the game dependencies.

`core/` is the same argument one layer up. A game package declares what
differs — which `TCG` it is, which repository holds its rows, which
models its cards and expansions validate into — and inherits the rest.

## Public imports

A game facade is a re-export module and nothing else. No logic, no
classes, no conditional imports.

```python
# scrydex/pokemon/__init__.py
from .client import PokemonClient
from .namespace import PokemonNamespace
from .models import (
    PokemonExpansion,
    PokemonListing,
    PokemonProduct,
    PokemonCard,
)
from .enums import (
    Supertype,
    Subtype,
    Rarity,
    ...
)

__all__ = (
    "PokemonClient",
    "PokemonCard",
    ...
)
```

Rules:

- Every public module declares `__all__`. It is the public API; anything
  absent from it may change without a major version. `tests/unit/test_surface.py`
  holds every facade to it.
- Two imports should be enough for ordinary work: the client and the
  game.
  ```python
  from scrydex import Scrydex
  from scrydex.pokemon import PokemonCard, Supertype
  ```
- Never modify `sys.path` or `sys.modules` to make an import work. A facade
  module is the only mechanism.
- Game names collide on purpose. `Rarity` exists in several games as a
  distinct type, and callers working across games alias the imports:
  ```python
  from scrydex.pokemon import Rarity as PokemonRarity
  from scrydex.mtg import Rarity as MTGRarity
  ```
  The root therefore exports no such name. `Language` used to be exported
  from both and is the mistake that settled it — see
  [004](../proposals/v4/complete/004-tighten-the-public-surface.md).
- `from scrydex.pokemon import *` must give the whole game and nothing
  from any other.
- `core/` is not public. `BaseClient`, `TCGClient`, `Namespace` and
  `BaseResource` are the classes this distribution's own game packages are
  built from; the root exports the clients, the configuration, the storage
  layer and the shared models, and not the bases under them.

## Why one tier

The facade layout keeps the public surface separate from the file layout,
so moving `card.py` does not change anybody's imports. That is the property
worth having, and `pokemon/__init__.py` is the whole of what provides it.

There used to be a `domains/` tier under it. It was removed for the reason
it had itself anticipated: `scrydex/pokemon/__init__.py` can re-export from
`scrydex/pokemon/models/card.py` just as easily as from
`scrydex/domains/pokemon/models/card.py`, so the extra tier was grouping
rather than insulation — one more layer containing no code for a
contributor to cross, and every game existing in two places.

Dropping the tier did not change one public import path, which is what made
it cheap. `core/` is the opposite case and is not a tier: it holds code, it
is what the game packages are built from, and the move that created it
changed no public import path either, because none of what it holds was
public.

## Naming

| Thing | Convention | Example |
|---|---|---|
| Game package | lowercase, underscore where the game's name has a space | `one_piece` |
| Client | game name plus `Client`, except the two whole-account ones | `PokemonClient`, `MTGClient`, `Scrydex`, `LocalScrydex` |
| Namespace | game name plus `Namespace` | `PokemonNamespace` |
| Model | game prefix plus type | `PokemonCard` |
| Shared model | type alone | `CardPrice`, `CardImage` |
| Enum | what it classifies, unprefixed | `Rarity` |
| Resource | plural noun plus `Resource`, with the game's prefix only where one game owns it | `CardsResource`, `PokemonListingsResource` |
| Private module member | leading underscore | `_request` |

Abbreviations follow the game, not the code style: `mtg` and `MTGClient`,
because nobody searches for `MagicTheGatheringClient`.

The underscore marks who a member is for, not who reads it. On a class
whose instances are an end-user surface — the clients, and the namespaces
reached through `TCGClient` — a member not meant for end users keeps its
underscore even when another SDK class reads it: making `Namespace._request`
or `BaseClient._http` public would put raw metered HTTP on every game
client's documented surface. The members a namespace and its resources read
across that line are documented on `NamespaceHost` (`core/client.py`), and
`config` is the only one of them that is public.
