# Namespace Resources

The reference for the namespace/resource upgrade. It supersedes the earlier
draft of this file, its review (`review.md`), and
`.local/branches/catalog-namespace/notes.md`.

- **Branch:** `domain-namespace`, reviewed at `351c7e8`
- **Baseline:** `pytest tests/unit` 1958 passed; `mypy` 1 pre-existing error
  (`storage/migrations/runner.py:41`, unrelated)

Every commit in [Migration](#migration) must leave both baselines unchanged.

---

## 1. Rules

| Layer | Owns | Example |
|---|---|---|
| **Client** | Which namespaces an EU can use | `Scrydex`, `PokemonClient` |
| **Namespace** | One game: path prefix, API version, the resources it serves, the flat call sites, and work that spans resources | `PokemonNamespace` → `pokemon/v1/` |
| **Resource** | One kind of object: how to retrieve, store and search it | `CardsResource` → `cards/` |
| **Repository** | One resource's tables | `CardRepository` → `{p}_cards` |

1. **A namespace is a game.** There is no namespace for a capability.
   `CardNamespace` and `ProductNamespace` are removed.
2. **A resource owns every path that returns its object,** including paths
   nested under a parent. `expansions/{id}/cards` returns cards, so it belongs
   to `CardsResource`.
3. **A resource is generic once two or more games serve it.** Until then it
   lives in its game's package and only that game's namespace exposes it.
4. **Namespace methods are the only call sites.** Resources are internal, and
   clients reach the namespace's methods through inheritance or an attribute.
5. **Coverage scope strings are stored data.** A URL builder may never change
   the string it produces without a migration.

---

## 2. Before

```
BaseNamespace                              # tcg, api_version, languages, _url, _request
├── CardNamespace[CardT, ExpansionT]       # cards + expansions methods, sync_catalog
│   └── PokemonNamespace / LorcanaNamespace / MTGNamespace / GundamNamespace
│       / OnePieceNamespace / RiftboundNamespace
├── ProductNamespace[ProductT]             # five product methods; mixed in before
│                                          #   CardNamespace by Pokemon and One Piece
└── TCGClient(BaseClient, BaseNamespace)   # core/client.py:644, a client that is
                                           #   its own namespace

BaseResource                               # path, _url, _require_storage, _only_local
├── CardsResource[CardT]                   # cards/
│   └── ExpansionCardsResource[CardT]      # + expansions/{id}/cards
├── ExpansionsResource[ExpansionT]         # expansions/
├── ProductsResource[ProductT]             # sealed/, expansions/{id}/sealed
└── PokemonListingsResource                # cards/{id}/listings, Pokemon only

EntityRepository[CardT, ExpansionT]        # one repository for cards + expansions
└── <Game>Repository × 6                   # Pokemon and One Piece add a product half,
                                           #   duplicated verbatim; Pokemon adds
                                           #   listing snapshots
```

```python
# lorcana/namespace.py:25
class LorcanaNamespace(CardNamespace[LorcanaCard, LorcanaExpansion]):
    tcg                 = TCG.LORCANA
    repository_cls      = LorcanaRepository
    cards_resource      = LorcanaCardsResource
    expansions_resource = LorcanaExpansionsResource

# pokemon/namespace.py:32
class PokemonNamespace(
    ProductNamespace[PokemonProduct],
    CardNamespace[PokemonCard, PokemonExpansion],
):
    products_resource = PokemonProductsResource

# pokemon/client.py:13 -- the whole class is a docstring
class PokemonClient(TCGClient, PokemonNamespace): ...
```

### Problems

- **`CardNamespace` is a capability, not a game.** Every game has cards and
  expansions, so it only adds a layer. `ProductNamespace` is a second base
  that Pokémon and One Piece mix in, with an MRO requirement
  (`core/namespace.py:851-852`) and a `super()` trick in `sync_catalog`
  (`core/namespace.py:1077-1085`, `type: ignore[misc]`).
- **`BaseResource` holds almost nothing.** It has `path`, `_url`,
  `_require_storage` and `_only_local` (`core/resource.py:33-108`). Fetching,
  paging, `limit`, plan checks, storage reads and writes, `max_age` and
  coverage are written three times, in `core/cards.py`, `core/expansions.py`
  and `core/products.py`, around the one shared function `sweep`
  (`core/collection.py:40`).
- **Fourteen per-game resource subclasses.** Each sets `model`, and declares
  `_namespace` and `_repository` as annotations only, to narrow
  `BaseResource._repository: Any` for mypy. None overrides behaviour.
- **`ExpansionCardsResource` is a variant every game uses,** so it isn't a
  variant.
- **`expansions/{id}/{path}` is built twice:** `core/cards.py:106-129` and
  `core/products.py:215-231`.
- **The product repository half is duplicated:** 67 lines in
  `pokemon/repository.py:203-373` and `one_piece/repository.py:38-207`,
  differing only in model name and table prefix. Because it lives in game
  packages, `StorageManager` can neither prune nor reindex products
  (`storage/manager.py:48-58`).
- **One repository serves two resources,** and `BaseClient._mark_stale` reaches
  through the namespace to it (`core/client.py:415-430`).
- **Underscored members are read across classes:** `client._config`,
  `_storage`, `_http`, `_read_plan`; `namespace._url`, `_request`,
  `_language_path`, `_client`; `resource._namespace`, `_storage` (from `sweep`).
- **The namespace is a pass-through for runtime state.** It reads
  `entity_ttl` and the storage connection only to hand them on to resources
  (`core/namespace.py:242-252`, `core/resource.py:47-51`).

Already correct, and kept:

- **`TCGClient` already makes a game client its own namespace,** with no
  forwarding methods, and is tested (`tests/unit/core/test_tcg_clients.py:89-130`).
- **Client and namespace names don't overlap** (measured: the intersection is
  empty).
- **All six path segments** match `TCG` (`lib/tcgs.py:21-26`) and
  `docs/api-endpoints.md`.

---

## 3. After

```
Namespace[CardT, ExpansionT, ProductT]     # tcg, api_version, prefix, call sites,
│                                          #   sync_catalog
├── PokemonNamespace / LorcanaNamespace / MTGNamespace / GundamNamespace
│   / OnePieceNamespace / RiftboundNamespace
└── TCGClient(BaseClient, Namespace[Any, Any, Any])

BaseResource[ModelT]                       # shared verbs, paging, storage, coverage
├── ExpansionsResource[ExpansionT]         # expansions/
└── ExpansionScopedResource[ModelT]        # + expansion_url()
    ├── CardsResource[CardT]               # cards/, expansions/{id}/cards
    └── ProductsResource[ProductT]         # sealed/, expansions/{id}/sealed

pokemon/
└── PokemonListingsResource                # cards/{id}/listings (game-specific)

storage/repositories/
├── CardRepository[CardT]
├── ExpansionRepository[ExpansionT]
└── ProductRepository[ProductT]
```

### 3.1 Namespaces

One per game.

| Namespace | `tcg` | Prefix | Products |
|---|---|---|---|
| `PokemonNamespace` | `TCG.POKEMON` | `pokemon/v1/` | yes |
| `LorcanaNamespace` | `TCG.LORCANA` | `lorcana/v1/` | — |
| `OnePieceNamespace` | `TCG.ONE_PIECE` | `onepiece/v1/` | yes |
| `GundamNamespace` | `TCG.GUNDAM` | `gundam/v1/` | — |
| `RiftboundNamespace` | `TCG.RIFTBOUND` | `riftbound/v1/` | API serves it; SDK doesn't yet ([§5](#5-open-decisions)) |
| `MTGNamespace` | `TCG.MTG` | `magicthegathering/v1/` | — |

A namespace defines:

- **`tcg`:** the first path segment.
- **`api_version`:** `"v1"` for every game today. Each namespace carries its
  own so a game can move independently. The existing name is kept.
- **The prefix:** the namespace builds it, with the optional language segment,
  so resources never handle languages.
- **Models:** `card_model`, `expansion_model`, and `product_model` (default
  `None`).
- **Flat call sites:** every EU-facing method, each forwarding to a resource.
- **`sync_catalog`:** expansions first, then cards, then products if present.
- **Game-specific resources:** only where rule 3 applies (Pokémon listings).

Namespaces aren't in `__all__`. EUs reach them through a client.

### 3.2 The `Namespace` class

```python
class Namespace[
    CardT:      CardEntity,
    ExpansionT: ExpansionEntity,
    ProductT:   ProductEntity,
]:
    tcg:         ClassVar[TCG]
    api_version: ClassVar[str] = "v1"

    # type[Any]: a ClassVar can't carry a type parameter. The instance
    # annotations below carry it instead.
    card_model:      ClassVar[type[Any]]
    expansion_model: ClassVar[type[Any]]
    product_model:   ClassVar[type[Any] | None] = None

    _cards:      CardsResource[CardT]
    _expansions: ExpansionsResource[ExpansionT]
    _products:   ProductsResource[ProductT] | None

    def __init__(self, client: NamespaceHost) -> None:
        self._client     = client
        self._cards      = CardsResource(self, self.card_model)
        self._expansions = ExpansionsResource(self, self.expansion_model)
        self._products   = (
            ProductsResource(self, self.product_model)
            if self.product_model is not None else None
        )

    async def get_card(self, card_id: str, **opts) -> CardT:
        return await self._cards.get(card_id, **opts)

    async def get_product(self, product_id: str) -> ProductT:
        return await self._require(self._products, "products").get(product_id)
```

```python
class OnePieceNamespace(Namespace[OnePieceCard, OnePieceExpansion, OnePieceProduct]):
    tcg             = TCG.ONE_PIECE
    card_model      = OnePieceCard
    expansion_model = OnePieceExpansion
    product_model   = OnePieceProduct


class MTGNamespace(Namespace[MTGCard, MTGExpansion, Never]):
    tcg             = TCG.MTG
    card_model      = MTGCard
    expansion_model = MTGExpansion
```

#### Typing notes

- **The model `ClassVar`s are `type[Any]`.** A `ClassVar` can't carry a type
  parameter, so typing it as `type[CardEntity]` makes `_cards` infer
  `CardsResource[CardEntity]`, and `get_card` then fails `mypy` (verified).
  The instance annotations carry `CardT`. This is the shape already used at
  `core/namespace.py:232,239`.
- **`Never` marks a game without products,** matching `None` at runtime.
  `mypy` accepts it against the bound, and a call like `mtg.get_product(...)`
  reveals `Never`. Note that `mypy` then treats the lines after the call as
  unreachable, rather than flagging the call itself.
- **The `TYPE_CHECKING` search stubs stay.** `**params: Unpack[CardParamsT]` is
  still illegal, so each game restates `search_cards` and `search_expansions`
  (and `search_products` if it has products) against its own params
  `TypedDict`, as today.
- **The model is passed to the resource explicitly.** A type parameter isn't
  available at runtime, so the resource can't learn its model any other way.

#### Missing resources

A resource with no model is `None`. Its methods raise `UnsupportedResourceError`:

- **Raised before any request,** so it costs no credits.
- **Carries `tcg` and `resource` as attributes.**
- **Lives in `errors.py`** under `LibraryError`, beside
  `UnsupportedLanguageError`. It's new: add it to the root `__all__` and
  `docs/errors.md`.

**Trade-off:** every game shows `get_product` and the other product methods in
autocompletion, so a mistake shows up only when the code runs. This is chosen
over per-capability base classes, so there's one namespace class with no
multiple inheritance.

### 3.3 Resources

| Resource | Paths | Games |
|---|---|---|
| `CardsResource[CardT]` | `cards/`, `expansions/{id}/cards` | all |
| `ExpansionsResource[ExpansionT]` | `expansions/` | all |
| `ProductsResource[ProductT]` | `sealed/`, `expansions/{id}/sealed` | Pokémon, One Piece |
| `PokemonListingsResource` | `cards/{id}/listings` | Pokémon (game-specific) |

#### `BaseResource[ModelT]`

What all generic resources share, lifted from the three copies:

- `path`, `model`, and `url()` built from the namespace prefix
- `fetch` and the page walk. `sweep` becomes a method, which removes its reads
  of `resource._namespace` and `resource._storage`.
- `limit`, credit-cap errors, storage reads and writes, `max_age`, coverage rows
- the verbs `get`, `get_all`, `search`, `sync`

These differ per resource and are **hooks**, not shared code:

| Hook | Cards | Expansions | Products |
|---|---|---|---|
| `include` params | `prices,pop_reports` | none | per `core/products.py` |
| Plan check before requesting | yes (`core/cards.py:224-231`) | no | per `core/products.py` |
| Features recorded on coverage | `served(wanted)` | none (`core/expansions.py:163-173`) | per `core/products.py` |
| `local=None` routing | `_can_serve_locally` | `AUTO_MAX_AGE` | always the API (`core/products.py:345`) |

#### `ExpansionScopedResource[ModelT]`

A base for resources that also have an expansion-scoped path (cards and
products). It adds one method:

```python
def expansion_url(self, expansion_id: str, *, language: str | None = None) -> str:
    return self._namespace._url("expansions", expansion_id, self.path, language=language)
```

This replaces both copies of the builder. It isn't on `BaseResource`, so
`ExpansionsResource` doesn't get a method that means nothing for it.

**The returned string is also the coverage scope.** `CardsResource` reads it
for search routing (`_can_serve_locally`, `core/cards.py:543`), for `sync`
(`:667`), and for expansion reads (`:781`, `:850`). Stored coverage rows are
keyed on it, e.g. `/pokemon/v1/expansions/base1/cards`. A test pins the exact
strings for every game, resource and language, and that test lands **before**
any refactor touches the builders.

`ExpansionCardsResource` is folded into `CardsResource`. Every game's cards
resource already subclasses it, so no game loses a method.

#### No per-game resource subclasses

The fourteen subclasses go away. What each provided moves:

| Was on the subclass | Now |
|---|---|
| `model = <Model>` | the namespace's `*_model`, passed to the constructor |
| `_repository: <Game>Repository` narrowing | the repository's own type parameter (`CardRepository[CardT]`; before the split, `EntityRepository[CardT, Any]`) |
| `_namespace: <Game>Namespace` narrowing | not needed: resources use only the base `Namespace` members |

#### Game-specific: Pokémon listings

Listings stay in `pokemon/`, unchanged. They don't follow the generic shape,
and only one game has them (rule 3):

- **Path:** `cards/{id}/listings`, following rule 2.
- **Storage:** a `ListingSnapshot` (top N listings for one card and sort
  order), keyed `(card_id, sort)` and replaced whole. Not one row per listing.
- **Methods:** `get_listings`, `discover_listings` and `refresh_listings` on
  `PokemonNamespace` only. Listings are not synced, so `sync_catalog` doesn't
  include them.
- **`listings/` and `listings/{id}` are refused on purpose.** The collection is
  unbounded, with no `total_count` that lets a page walk finish, and no
  timestamp that makes a stored result trustworthy (`pokemon/listings.py:1-17`,
  `docs/api-endpoints.md:74-81`).

If a second game gains listings, revisit making them generic, starting from the
snapshot design.

### 3.4 Repositories

`EntityRepository[CardT, ExpansionT]` splits into one repository per generic
resource, in `storage/repositories/`:

| Repository | Tables | Notes |
|---|---|---|
| `CardRepository[CardT]` | `{p}_cards`, `{p}_pop_reports`, `{p}_prices` | `upsert_card` also writes the expansion through `ExpansionRepository` |
| `ExpansionRepository[ExpansionT]` | `{p}_expansions` | |
| `ProductRepository[ProductT]` | `{p}_products` | `upsert_product` also writes the expansion through `ExpansionRepository`. Replaces the duplicated product halves. |

The Pokémon listing snapshot stays on the Pokémon repository.

Constraints the split must keep:

- **Expansions are written alongside cards and products.** A card or product
  carries its whole expansion, and on Lorcana, MTG and Gundam that's the only
  way an expansion is ever stored, because their APIs have no usable expansion
  collection (`docs/api-endpoints.md:116,125-127,154`). `get_expansion` is
  free only because of it. `CardRepository` and `ProductRepository` each hold
  the `ExpansionRepository` for that.
- **Repositories never open transactions.** `ScrydexStorage.transaction` isn't
  re-entrant: a nested `transaction()` deadlocks (`storage/storage.py:285`). The
  page walk holds one transaction per page over cards, dynamic tables and
  expansions together (`core/collection.py:133`), and `mark_stale` holds one
  over cards and coverage. The caller owns the block, as today.
- **`StorageManager` needs both writers.** Its rebuild loop routes by the
  table's resource segment (`storage/manager.py:48,573-595,698-709`). It builds
  a `CardRepository` and an `ExpansionRepository` (and a `ProductRepository`)
  where it used to build one `EntityRepository`.
- **Repositories take the connection from the host, not the namespace.** The
  resource builds its own repository from `NamespaceHost`, so the namespace
  stops passing storage state along.

### 3.5 Clients

```
Scrydex.pokemon.get_card()   ─┐
PokemonClient.get_card()     ─┴→ PokemonNamespace.get_card() → CardsResource.get()
Scrydex.mtg.get_card()          → MTGNamespace.get_card()     → CardsResource.get()
```

- **`Scrydex` and `LocalScrydex`** hold one instance of each namespace.
- **Game clients stay as they are:** `class PokemonClient(TCGClient, PokemonNamespace)`,
  docstring only. `TCGClient` writes the two-step `__init__` once
  (`BaseClient.__init__`, then `self._namespace_base.__init__(self, self)`).
  `_namespace_base` stays, because the two `__init__` signatures differ and
  reading the namespace from the MRO would pick `BaseClient`.
- **`TCGClient` becomes `TCGClient(BaseClient, Namespace[Any, Any, Any])`.** It
  gains the generic call sites against models it never declares. That's
  harmless, because nothing instantiates `TCGClient` directly.
- **Name overlap stays tested.** `BaseClient` and `Namespace` share no names
  today. Extend `tests/unit/core/test_tcg_clients.py` so the check also covers
  `Namespace` after the fold, and add `request` and `url` to the
  no-leak assertion (`:201-203`).

#### `NamespaceHost`

A `Protocol` for exactly what namespaces and resources read from a client.
`BaseClient` satisfies it.

| Member | Used for |
|---|---|
| `_http: ScrydexHTTP \| None` | requests; `None` means a local-only client |
| `_storage: ScrydexStorage` | transactions, coverage, the connection for repositories |
| `config: ScrydexConfig` | `storage.enabled`, `entity_ttl`, `endpoint_ttl` |
| `plan: Plan \| None` | feature checks |
| `require(*features)` | plan gating before a request |
| `_read_plan()` | first-request plan read |

The underscores in this table follow the visibility decision in
[§5](#5-open-decisions). `AccountNamespace` (`account/namespace.py:31`) isn't
a `Namespace`, and stays outside the protocol.

### 3.6 Docstrings

- **Namespace methods** carry the full EU-facing NumPy docstring. Both
  `Scrydex.pokemon` and `PokemonClient` show it.
- **Resource methods** carry a short maintainer docstring about *how*, e.g.
  "storage first, then `fetch`". They don't repeat EU-facing parameter text.

---

## 4. Decisions answered

The earlier `catalog-namespace` note argued against two of these decisions.
How each is resolved:

- **"Don't split the repository: both halves share one `__init__`, coverage and
  `sync_catalog`."** The split keeps those connections explicit instead of
  implicit. The expansion write goes through `ExpansionRepository`,
  transactions stay with the caller, and `sync_catalog` was always the
  namespace's. What the split buys is products in `storage/`, so
  `StorageManager` can see them.
- **"Group `expansions/{id}/cards` with what it returns, not its URL."** Agreed,
  and now rule 2. The draft of this doc had moved it to `ExpansionsResource`.
  The review showed that path is also the cards coverage key, so it stays on
  `CardsResource`.
- **Its rename (`CardNamespace` → `CatalogNamespace`)** is superseded:
  `CardNamespace` is removed.

---

## 5. Open decisions

Each has a recommended default. The migration assumes the default unless
changed.

| # | Decision | Recommended default |
|---|---|---|
| D1 | **Visibility of members read across classes.** Because `TCGClient` *is* a namespace, making `namespace._request` or `client._http` public puts raw metered HTTP on every game client's public surface. `client.storage` is also already taken by the public `StorageManager` (`core/client.py:89-94`). | Amend the rule: **on a class whose instances are an EU surface (clients, and namespaces through `TCGClient`), members not meant for EUs keep the underscore even when another SDK class reads them.** `NamespaceHost` documents them. Only `config` becomes public. |
| D2 | **Riftbound sealed products.** Its API serves `sealed/{id}` (`docs/api-endpoints.md:187`), but there's no `RiftboundProduct`. | Leave it as `Never` for this upgrade. Add "Riftbound sealed products" to the roadmap as feature work; under this design it's a model plus `product_model = RiftboundProduct`. |
| D3 | **`SyncResult`'s shape.** It's a three-field `NamedTuple` (`lib/sync.py:11`). | Unchanged. Listings aren't synced, so there's no fourth count. |
| D4 | **Building every namespace eagerly** (`clients/unified.py:44-49`, `clients/local.py:74-79`). | Out of scope (see [§7](#7-follow-ups)). |

---

## 6. Migration

Each commit leaves `pytest tests/unit` at 1958+ passed and `mypy` at its one
pre-existing error. Items inside a commit land together.

**Commit 0: safety net.**

- [ ] Add a test pinning every coverage scope string: each game × `cards` /
      `sealed` × expansion-scoped / collection × each language path. It must
      pass on the current tree.

**Commit 1: renames, no behaviour.**

- [ ] Rename `BaseNamespace` → `Namespace`. `CardNamespace` and
      `ProductNamespace` stay for now. Update `core/__init__.py.__all__`,
      `docs/architecture.md:88-91,189-190`, and `tests/unit/test_surface.py:155-171`.
- [ ] Apply D1: `client._config` → `client.config`. Update
      `tests/unit/core/test_tcg_clients.py:106-130`.

**Commit 2: lift the shared resource machinery.**

- [ ] Move `fetch`, the page walk, `limit`, storage reads and writes,
      `max_age`, coverage, and the verbs onto `BaseResource`, with the four
      hooks in [§3.3](#baseresourcemodelt). `sweep` becomes a method.
- [ ] Add `ExpansionScopedResource` with `expansion_url()`. Delete both
      builders. The Commit 0 pin test must still pass unchanged.

**Commit 3: fold `ExpansionCardsResource` down.**

- [ ] Move `get_by_expansion` and `fetch_by_expansion` into `CardsResource`.
      Delete the class. Update `core/cards.py.__all__`,
      `core/__init__.py.__all__`, the six `<game>/cards.py`,
      `tests/unit/core/test_cards.py`, `docs/architecture.md:91` and
      `docs/resources.md`.

**Commit 4: extract `ProductRepository`.**

This comes before Commit 5: removing the product resource subclasses needs the
product methods on a typed, shared repository.

- [ ] Move the duplicated product half into
      `storage/repositories/ProductRepository[ProductT]`, holding the
      `ExpansionRepository`-side write as `upsert_product` does today. Pokémon
      and One Piece repositories drop their copies.
- [ ] Route product bodies in `StorageManager._ENTITIES` so `prune` and
      `rebuild` cover products (`storage/manager.py:48-58`, `_held_keys`, the
      rebuild loop). Tests in `tests/unit/storage/test_manager.py`.

**Commit 5: the generic namespace.** One type-level change, so it lands whole.

- [ ] Fold `CardNamespace` and `ProductNamespace` into
      `Namespace[CardT, ExpansionT, ProductT]`, as in [§3.2](#32-the-namespace-class).
      `card_model`, `expansion_model` and `product_model` replace
      `repository_cls`, `cards_resource`, `expansions_resource` and
      `products_resource`. The `sync_catalog` `super()` trick and its
      `type: ignore[misc]` go too.
- [ ] Remove the fourteen per-game resource subclasses. Narrow the repository
      through its type parameter (`EntityRepository[CardT, Any]` until
      Commit 7; `ProductRepository[ProductT]`).
- [ ] Add `UnsupportedResourceError` (errors, root `__all__`, `docs/errors.md`).
- [ ] `sync_catalog` on `Namespace`: expansions, cards, then products if
      present. `SyncResult` unchanged (D3).
- [ ] Update each `<game>/__init__.py.__all__`, `<game>/namespace.py`,
      `tests/support/cases.py`, `tests/integration/conftest.py`,
      `tests/integration/test_refresh.py`, `tests/unit/core/test_cards.py`,
      `test_collection.py`, `test_expansions.py`,
      `tests/unit/storage/test_repositories.py`,
      `tests/unit/pokemon/test_languages.py`,
      `tests/unit/pokemon/test_resources.py`.

**Commit 6: `NamespaceHost`.** Type-level only: no client gains or loses a
method.

- [ ] Add the `Protocol` ([§3.5](#namespacehost)).
- [ ] `TCGClient(BaseClient, Namespace[Any, Any, Any])`. Keep `_namespace_base`.
- [ ] Extend the client tests: name overlap against `Namespace`, and `request`
      and `url` in the no-leak assertion.

**Commit 7: split the card and expansion repositories.** The riskiest commit,
because it is the only one that changes how stored data is read.

- [ ] Split `EntityRepository[CardT, ExpansionT]` into `CardRepository[CardT]`
      and `ExpansionRepository[ExpansionT]` ([§3.4](#34-repositories)).
      `CardRepository.upsert_card` writes the expansion through
      `ExpansionRepository`. No repository opens a transaction.
- [ ] Resources build their repositories from `NamespaceHost`. The namespace
      stops reading `entity_ttl` and the connection.
- [ ] `StorageManager._entities` builds both repositories
      (`storage/manager.py:573-595,698-709`).
- [ ] Move staleness onto the cards resource: `CardsResource.mark_stale(expansion_ids, **includes)`,
      with `BaseClient._mark_stale` calling it through the namespace, not
      `getattr(namespace, "repository")` (`core/client.py:415-430`).
- [ ] Update `storage/repositories/__init__.py.__all__`,
      `storage/__init__.py.__all__`, `tests/unit/storage/test_repositories.py`,
      `test_coverage.py`, `test_schema.py`, `test_entities.py`,
      `docs/cache.md`, `docs/testing.md`.

**Commit 8: docs.**

- [ ] Move EU-facing docstrings to namespace methods, and shorten resource
      docstrings.
- [ ] Rewrite `docs/resources.md:166-229` and
      `docs/architecture.md:80-99,189-190,219-228` (the naming table still says
      `PokemonCardsResource`). Update `docs/queries.md` and
      `docs/api-endpoints.md`, which name `CardNamespace` and
      `ProductNamespace`.
- [ ] Record the D1 visibility amendment in the conventions doc.
- [ ] Mark `.local/branches/catalog-namespace/notes.md` as superseded by this
      file, pointing to [§4](#4-decisions-answered).
- [ ] Regenerate the `graft/` cards for every renamed or removed symbol (22
      files mention them).

---

## 7. Follow-ups

Outside this upgrade, but in the same layers:

- **Build namespaces only when first used.** Every client builds all six
  namespaces eagerly. `account` and `images` already use `cached_property` for
  this. *Catch:* `_namespace_map` (`core/client.py:439-451`) finds namespaces by
  scanning `vars(self)`, and a `cached_property` that hasn't been used isn't
  there. Event dispatch would silently miss unused namespaces, so that lookup
  has to change first.
- **Riftbound sealed products** (D2).
- **Listings in `StorageManager`.** Products are covered by Commit 4. The
  Pokémon listing snapshots still can't be pruned or reindexed, because
  `storage/` can't import `pokemon/`. Fix this if listings ever become generic,
  or give the snapshot table its own route.