# Clients

A client is the SDK entry point. It owns the shared infrastructure, exposes
the game surface, and is the only thing a user constructs.

## Why a hierarchy

Most callers want one game. Handing them a client with every game
namespace attached means every namespace is imported, constructed, and
visible in autocomplete for no reason. Game clients exist so a Pokémon
application holds a Pokémon client, and `Scrydex` exists so an application
that needs everything does not assemble six clients by hand.

Both paths share one set of infrastructure. A game client is not a
reimplementation; it is the same namespace class behind a narrower
surface.

## Hierarchy

```mermaid
flowchart TD
    A["BaseClient"]
    B["TCGClient"]
    C["Scrydex"]
    D["LocalScrydex"]

    A --> B
    A --> C
    A --> D

    B --> E["PokemonClient"]
    B --> F["MTGClient"]
    B --> G["LorcanaClient"]
    B --> H["GundamClient"]
    B --> I["OnePieceClient"]
    B --> J["RiftboundClient"]

    style A fill:#374151,color:#fff
    style B fill:#1e40af,color:#fff
    style C fill:#166534,color:#fff
    style D fill:#7e22ce,color:#fff
    style E fill:#F5C542,color:#000,stroke:#D6A51D
    style F fill:#6B4EFF,color:#fff,stroke:#4933CC
    style G fill:#D9A441,color:#000,stroke:#A87924
    style H fill:#D94343,color:#fff,stroke:#A52D2D
    style I fill:#E53935,color:#fff,stroke:#B71C1C
    style J fill:#20A89A,color:#fff,stroke:#14796F
```

| Class | Role | Public |
|---|---|---|
| `BaseClient` | Config, session, storage, plan and lifecycle. | No |
| `TCGClient` | `BaseClient` plus one game namespace, for that game's own client. | No |
| `Scrydex` | Every game namespace on one runtime, plus account-level operations. | Yes |
| `LocalScrydex` | The same namespaces, answered from the database alone. | Yes |
| `PokemonClient` and the five others | One game each. | Yes |

`BaseClient` and `TCGClient` are internals. They live in
`scrydex.core`, below the game packages, because
`scrydex/pokemon/client.py` inherits the second of them — see
[architecture.md](architecture.md#strata) for the direction that buys and
for why nothing a game namespace inherits from lives in `clients/`. They
are not exported from `scrydex`; their contract is the private attributes
the strata read of one another, and it is not something the package
promises to keep stable.

A game client is both halves at once:
`class PokemonClient(TCGClient, PokemonNamespace)`. `BaseClient` owns the
runtime, `PokemonNamespace` owns the calls, and every method the namespace
gains arrives on the client with it, with nothing to keep in step.

## Construction

Every client takes one argument, a config, because every client builds the
same infrastructure from it.

```python
from scrydex import Scrydex, ScrydexConfig, Plan

client = Scrydex(ScrydexConfig(
    api_key = "...",
    team_id = "...",
    plan    = Plan.STARTER,
))
```

`api_key` and `team_id` are the only values this client requires and may
also come from the environment or a `.env` file, which is what `Scrydex()`
with no argument reads. Everything else is optional and documented in
[config.md](config.md). `LocalScrydex` takes the same `ScrydexConfig` and
requires the other half of it: a `storage.db_path` with a database behind
it, and no credentials at all.

## Lifecycle

A client owns one transport and one database connection, and is responsible
for releasing them.

```python
async with PokemonClient() as client:
    card = await client.get_card("me1-1")
```

Requirements:

- Every client implements `__aenter__` and `__aexit__`.
- Entering a client reads the usage endpoint, which proves the credentials
  and derives the plan. It costs no credit, and a client that cannot do
  both does not open — see [usage.md](usage.md). `LocalScrydex` has no
  credentials and no plan to read, so entering it does nothing.
- `close()` releases the transport and the database connection, and is
  idempotent. A client never reopens either: the one place that sends
  reads the plan if the context manager did not, so a client that was
  never entered still works, and one that was closed does not.
- Infrastructure is built once in `__init__`, not per request.
- Nothing above `api/` constructs an `httpx` client. A namespace receives
  the session from its client; it never creates one.

Constructing a client must not perform I/O. Reading the plan does perform
I/O and happens on entering the context or on the first request, never in
`__init__`, so that building a client cannot raise a network error. The
database connection is the same bargain: `ScrydexStorage` opens it on its
first query.

## Namespaces

The unified clients hold game namespaces; a namespace holds its calls.
There are no resource attributes in between — a resource is built by its
namespace and is not part of the surface.

```python
# Unified client: the namespace, then the call.
async with Scrydex() as client:
    card      = await client.pokemon.get_card("me1-1")
    expansion = await client.pokemon.get_expansion("me1")
    snapshot  = await client.pokemon.get_listings("me1-1")

# Game client: the call directly.
async with PokemonClient() as client:
    card = await client.get_card("me1-1")
```

Six namespaces: `pokemon`, `mtg`, `lorcana`, `gundam`, `one_piece` and
`riftbound`. Four of them serve cards and expansions and nothing else,
which is every endpoint the API has for them. `one_piece` also serves
sealed products and `pokemon` serves those and listings, and those calls
are declared on the namespace that has them, never left on a shared base to
answer with a 404 that cost a credit. That is the rule from
[resources.md](resources.md) applied at the namespace.

`client.pokemon` on a unified client and a `PokemonClient` are the same
`PokemonNamespace` class, so anything learned on one transfers to the other.
That is one list of calls rather than two kept in agreement, and
`tests/test_unified_client.py` asserts both paths give the same class with
the same methods.

Account-level operations belong to the client, not to a game namespace,
because they are not game-specific:

```python
usage = await client.usage()           # live account usage
info  = await client.storage.stats()   # what the local database holds
```

`client.storage` is the whole management surface -- `stats`, `coverage`,
`prune`, `reindex`, `clear` and `vacuum` -- and
[cache.md](cache.md#management) is where it is documented. It is named
`storage` and not `cache` because what it manages is data the account paid
for, and "cache" is the wrong word to read before deciding whether
something is safe to clear. There is no `client.usage_report()`: local
credit tracking is not built, and `usage()` is the API's own reading.

## Shared infrastructure

| Layer | Owned by | Shared between |
|---|---|---|
| Transport | the client | every namespace it exposes |
| Storage | the client | every namespace it exposes |
| Plan | the client | every namespace it exposes |
| Error hierarchy | the package | everything |

One consequence matters: two clients in one process do not share a
connection or a plan reading, so each pays its own first request and their
spending is independent. Construct one client per process. This is stated
in [usage.md](usage.md) as a documented limitation rather than treated as a
bug.
