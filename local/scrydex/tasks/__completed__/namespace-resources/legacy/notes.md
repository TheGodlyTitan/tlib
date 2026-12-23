# Namespace Resources

## Overview

Namespaces and resources don't have a clear boundary. The goal is one rule for
each layer:

| Layer | Owns | Example |
|---|---|---|
| **Client** | Which namespaces an EU can use | `Scrydex`, `PokemonClient` |
| **Namespace** | One game: its path prefix, API version, the resources it serves, and the flat call sites | `PokemonNamespace` → `pokemon/v1/` |
| **Resource** | One endpoint: how to retrieve, store and search one kind of object | `CardsResource` → `cards/` |

A namespace relates only to its game. A resource relates only to its endpoint.

---

## Before

### Classes

```
BaseNamespace                              # tcg, api_version, languages, _url, _request
├── CardNamespace[CardT, ExpansionT]       # cards + expansions methods, sync_catalog
│   └── PokemonNamespace / LorcanaNamespace / MTGNamespace / GundamNamespace
│       / OnePieceNamespace / RiftboundNamespace
├── ProductNamespace[ProductT]             # the five product methods, mixed in
│                                          #   before CardNamespace by Pokemon
│                                          #   and One Piece
└── TCGClient(BaseClient, BaseNamespace)   # core/client.py:644 -- a client that
                                           #   is its own namespace

BaseResource                               # path, _url, _require_storage, _only_local
├── CardsResource[CardT]                   # cards/
│   └── ExpansionCardsResource[CardT]      # + expansions/{id}/cards
├── ExpansionsResource[ExpansionT]         # expansions/
├── ProductsResource[ProductT]             # sealed/, expansions/{id}/sealed
└── PokemonListingsResource                # cards/{id}/listings, Pokemon only

EntityRepository[CardT, ExpansionT]        # one repository for cards + expansions
└── PokemonRepository / OnePieceRepository # + the product half, duplicated verbatim
                                           #   (and Pokemon's listing snapshots)
```

`BaseResource` (`core/resource.py:33-108`) is thin: `path`, `_url`,
`_require_storage` and `_only_local`, and nothing else. Fetching, page
walks, `limit`, plan checks, storage reads and writes, `max_age` and
coverage rows are not on it -- they are written per resource in
`core/cards.py`, `core/expansions.py` and `core/products.py`, over the
one shared page walk `sweep` in `core/collection.py:40`.

```python
# lorcana/namespace.py:25
class LorcanaNamespace(CardNamespace[LorcanaCard, LorcanaExpansion]):
    tcg                 = TCG.LORCANA
    repository_cls      = LorcanaRepository
    cards_resource      = LorcanaCardsResource
    expansions_resource = LorcanaExpansionsResource

# pokemon/namespace.py:32 -- the two games with products mix in a second base
class PokemonNamespace(
    ProductNamespace[PokemonProduct],
    CardNamespace[PokemonCard, PokemonExpansion],
):
    products_resource = PokemonProductsResource
```

### Call chains

```
Scrydex.pokemon.get_card()  → PokemonNamespace.get_card() → CardsResource.get()
PokemonClient.get_card()    → PokemonNamespace.get_card() → CardsResource.get()
```

`PokemonClient` does not forward: it is
`class PokemonClient(TCGClient, PokemonNamespace)` (`pokemon/client.py:13`,
34 lines of docstring and nothing else), and `TCGClient`
(`core/client.py:644-669`) already builds the two halves in order --
`BaseClient.__init__`, then `self._namespace_base.__init__(self, self)`.
MRO: `PokemonClient → TCGClient → BaseClient → PokemonNamespace →
ProductNamespace → CardNamespace → BaseNamespace`.

### Problems

- **`CardNamespace` is a namespace in name only.** Every game has cards and
  expansions, so "a namespace with cards" is just "a namespace". The class only
  forwards calls and wires things up.
- **The resources are coupled.** One `EntityRepository[CardT, ExpansionT]`
  serves both, and `ExpansionCardsResource` is an extra variant only some games
  use.
- **Each game needs subclasses that add nothing.** `LorcanaCardsResource`
  exists only to set `model`. All fourteen of them are the same four lines:
  `model = <Model>`, plus `_namespace: <Game>Namespace` and
  `_repository: <Game>Repository`, which are annotation-only and exist to
  narrow `BaseResource._repository: Any` for mypy.
- **Optional endpoints have a place, and it is the wrong one.** Sealed
  products are in `core/` (`ProductNamespace`, `ProductsResource`) but
  reached through a second base class; their repository half is duplicated
  verbatim between `pokemon/repository.py:203-373` and
  `one_piece/repository.py:38-207`, 67 lines differing only in the model
  name and the table prefix. Listings are not in `core/` at all
  (`pokemon/listings.py`), and `StorageManager` can prune and reindex
  neither (`storage/manager.py:48-58`) because `storage/` cannot import a
  game package.
- **`PokemonClient` does not forward.** `TCGClient` already makes the client
  its own namespace. What is left is that `TCGClient` subclasses
  `BaseNamespace`, so a namespace base that gained card methods would put
  them on a class that declares no models.
- **Underscored members are read across classes:** `client._config`,
  `client._storage`, `client._http`, `client._read_plan`, `namespace._url`,
  `namespace._request`, `namespace._language_path`, `namespace._client`, and
  -- from the module function `sweep` -- `resource._namespace`,
  `resource._storage` (`core/collection.py:118,133,172`). `client.plan` and
  `client.require` are already public and already read this way
  (`core/cards.py:103,225`).

---

## After

### Namespaces

`Namespace` is the base class. There is one subclass per game.

| Namespace | `tcg` | Path prefix |
|---|---|---|
| `PokemonNamespace` | `TCG.POKEMON` | `pokemon/v1/` |
| `LorcanaNamespace` | `TCG.LORCANA` | `lorcana/v1/` |
| `OnePieceNamespace` | `TCG.ONE_PIECE` | `onepiece/v1/` |
| `GundamNamespace` | `TCG.GUNDAM` | `gundam/v1/` |
| `RiftboundNamespace` | `TCG.RIFTBOUND` | `riftbound/v1/` |
| `MTGNamespace` | `TCG.MTG` | `magicthegathering/v1/` |

Every segment here already matches `TCG` (`lib/tcgs.py:21-26`) and the path
blocks in `docs/api-endpoints.md:164,183`, so none of the six needs
verifying. `api_version` is the attribute's name today, not `version`.

A namespace defines:

- **`tcg`:** the game, from the `TCG` enum. It gives the first path segment.
- **`version`:** the API version. Everything is `"v1"` today, but each
  namespace carries its own version so a game can move to a new one
  independently.
- **`prefix(language)`:** the full path prefix, including the optional language
  segment. The namespace builds it, so resources never handle languages
  themselves.
- **Models:** one class variable per resource. `None` means the game's API
  doesn't serve that endpoint.
- **Flat call sites:** the methods EUs call, which forward to resources.
- **`sync_catalog`:** syncs every resource the namespace serves, expansions
  first.

Namespaces aren't exported (they're not in `__all__`). EUs reach them only
through a client.

### Resources

A resource owns one endpoint. It is generic over the model it returns and is
given that model by the namespace, so no per-game resource subclasses are
needed.

| Resource | Path |
|---|---|
| `CardsResource[CardT]` | `cards/` |
| `ExpansionsResource[ExpansionT]` | `expansions/`, and `expansions/{id}/cards` |
| `ListingsResource[ListingT]` | `listings/` *(see Listings and sealed products)* |
| `ProductsResource[ProductT]` | `sealed/`, and `expansions/{id}/sealed` |

`BaseResource` holds what all resources share:

- `path`, plus `url()` built from the namespace prefix and `path`
- fetching, page walks, `limit`, plan checks and credit-cap errors
- storage reads and writes, `max_age`, and coverage rows
- the verbs `get`, `get_all`, `search` and `sync`
- its own table access, over the storage connection the namespace provides

Only the first of those five is on `BaseResource` today. The other four
are written three times over -- `core/cards.py`, `core/expansions.py`,
`core/products.py` -- around the one page walk they do share,
`sweep` (`core/collection.py:40`). What differs per resource is real and
has to survive the lift: cards carry `include=prices,pop_reports` and a
plan check (`core/cards.py:224-231`), expansions carry neither and record
no coverage features (`core/expansions.py:163-173`), and products route
`local=None` to the API unconditionally (`core/products.py:345`) where
cards and expansions each have their own `local=None` rule
(`_can_serve_locally`, `AUTO_MAX_AGE`). Pulling the four onto
`BaseResource` means hook points for those, not one implementation.

#### Repositories

Splitting `EntityRepository[CardT, ExpansionT]` into per-resource table
access is a bigger change than the method list suggests. What each method
touches today:

| Method | Reads | Writes |
|---|---|---|
| `upsert_card` | — | `{p}_cards`, `{p}_pop_reports`, `{p}_prices`, **`{p}_expansions`** |
| `_upsert_dynamic` | — | `{p}_pop_reports`, `{p}_prices` |
| `get_card` | `{p}_cards` + the two dynamic tables, inlined | — |
| `get_pop_reports` / `get_prices` | `{p}_pop_reports` / `{p}_prices` | — |
| `count_cards` | `{p}_cards` | — |
| `get_all_cards` | `{p}_cards` + dynamic | — |
| `search_cards` | `{p}_cards` + dynamic | — |
| `get_expansion_cards` | `{p}_cards` + dynamic | — |
| `card_is_fresh` | `{p}_cards` | — |
| `mark_stale` | — | `{p}_cards` |
| `upsert_expansion` | — | `{p}_expansions` |
| `get_expansion` | `{p}_expansions` | — |
| `get_all_expansions` | `{p}_expansions` | — |
| `search_expansions` | `{p}_expansions` | — |
| `expansion_is_fresh` | `{p}_expansions` | — |

Per-game, on top of that: `upsert_product` writes `{p}_products` **and
`{p}_expansions`** (`one_piece/repository.py:38-69`,
`pokemon/repository.py:203-234`), and `upsert_snapshot` writes
`scrydex_pokemon_listings` only.

Three things the split has to carry:

- **Two writes cross tables, both the same way.** `upsert_card`
  (`storage/repositories/entities.py:255`) and `upsert_product` each end with
  `await self.upsert_expansion(payload["expansion"])`, because "a card
  carries its whole expansion, so the expansion row rides along free, which
  may be the only way an expansion is ever stored on a game the API serves no
  expansion collection for". That is not an optimisation -- Lorcana, MTG and
  Gundam are documented without a usable expansion collection
  (`docs/api-endpoints.md:116,125-127,154`), so `get_expansion` is free *only*
  because of it. After the split, the cards repository and the products
  repository each need the expansions repository, or that write moves up into
  the resource.
- **One transaction already spans both tables.** The cards sweep takes one
  transaction per page (`core/collection.py:133`) and writes cards, pop
  reports, prices and expansions inside it. `ScrydexStorage.transaction` is
  "one block at a time, and not re-entrant: a `transaction()` inside a
  `transaction()` deadlocks" (`storage/storage.py:285`), so the split
  repositories must stay transaction-free and leave the block to the caller,
  exactly as `Repository` does now. `BaseClient._mark_stale`
  (`core/client.py:424-430`) is the other such block: one transaction over
  `repository.mark_stale` (cards) and `coverage.mark_stale`.
- **`StorageManager` needs one object that writes both.** `_entities`
  (`storage/manager.py:573-595`) builds a bare `EntityRepository` with a
  table prefix and no model, and the rebuild loop calls `upsert_card` or
  `upsert_expansion` on it depending on the table name
  (`storage/manager.py:698-709`). After the split it needs two, and
  `_ENTITIES` (`storage/manager.py:48`) has to keep routing on the resource
  segment of the request path.

#### Expansion cards

`expansions/{id}/cards` belongs to `ExpansionsResource`, which owns the request
and the paging. It hands each page to the namespace's `CardsResource`, which
parses and stores the cards, so card storage is defined in one place. This
replaces `ExpansionCardsResource`.

> **Review:** the request and the paging cannot move without taking card
> storage with them. `sweep` (`core/collection.py:40-178`) is one loop that
> requests a page, writes it, validates it and finally writes the coverage
> row; it is given the model, the write callable, `nested=("expansion",)`,
> `params={"include": ...}` and a `served` callback all at once
> (`core/cards.py:281-295`). There is no seam in it at "hand the page over".
>
> The path, meanwhile, cannot move at all. `_expansion_url`
> (`core/cards.py:106-129`) is not only the request path, it is the
> **coverage scope string**, and `CardsResource` reads it from three places
> that have nothing to do with fetching an expansion's cards:
> - `_can_serve_locally` (`core/cards.py:543`), which is `search_cards`
>   routing: it asks `coverage.is_complete(self._expansion_url(id), held)`
>   once per expansion the query is confined to;
> - `sync` (`core/cards.py:667`), for the `expansion_id` scope;
> - `get_by_expansion` / `fetch_by_expansion`
>   (`core/cards.py:781,850`).
>
> So after the move, `CardsResource.search` would have to reach into
> `ExpansionsResource` to learn its own coverage key -- a new dependency in
> the direction this doc is trying to remove. The scope strings are also
> live data: a database in the field holds coverage rows keyed on
> `/pokemon/v1/expansions/base1/cards`, and any builder that produces a
> different string orphans them silently and re-buys the expansion.
>
> `ProductsResource` has the identical builder
> (`core/products.py:215-231`, `expansions/{id}/sealed`), so the real
> duplication is `expansions/{id}/{self.path}` written twice.
>
> **Suggested alternative:** lift `_expansion_url` to `BaseResource` as
> `expansion_url()` -- it is `self._namespace.url("expansions",
> expansion_id, self.path, language=...)` for both resources, so one
> four-line method deletes the copy and keeps every scope string byte-identical.
> Keep the two reads of `expansions/{id}/cards` on `CardsResource` (dropping
> `ExpansionCardsResource` by folding them down into `CardsResource`, which
> is the half of this item that is free: every game's cards resource already
> subclasses `ExpansionCardsResource`, so no game loses anything).
> `ExpansionsResource` then owns `expansions/` and nothing nested under it.

#### Per-game resources

Each game gets each resource bound to its own model. The fourteen subclasses
carry one more thing than `model`: `_namespace: <Game>Namespace` and
`_repository: <Game>Repository`, annotation-only, which is how
`self._repository.get_card(...)` types as `PokemonCard | None` rather than
`Any` (`BaseResource._repository: Any`, `core/resource.py:45`). Removing the
subclasses removes that narrowing, so the repository has to arrive as a type
parameter -- `CardsResource[CardT, RepositoryT]`, or a repository generic
over its own model -- or every repository call inside the resources goes back
to `Any`.

Each game gets each resource bound to its own model:

```
PokemonNamespace
├── CardsResource[PokemonCard]
├── ExpansionsResource[PokemonExpansion]
├── ListingsResource[PokemonListing]
└── ProductsResource[PokemonProduct]
```

#### Listings and sealed products

Both already exist, which changes what these two items are.

**Sealed products** are built: `ProductEntity` (`lib/models/entity.py:45`),
`ProductsResource` at `path = "sealed"` (`core/products.py:33,55`), the five
`ProductNamespace` methods (`core/namespace.py:845`), `PokemonProduct` and
`OnePieceProduct`, and the tables in `storage/schema/pokemon.sql:20` and
`one_piece.sql:12`. Two games have them. `docs/api-endpoints.md:33-36` says
Riftbound's API serves `sealed` too and the SDK does not; Lorcana's, Gundam's
and MTG's do not. So this item is a **move**, not new work: fold
`ProductNamespace` into `Namespace` behind `product_model`, and delete the
mixin.

**Listings** are built too, and deliberately not in the shape this doc
proposes: `PokemonListingsResource` (`pokemon/listings.py:45`),
`PokemonListing` (`ListingEntity`), `ListingSnapshot`,
`scrydex_pokemon_listings`, and `get_listings` / `discover_listings` /
`refresh_listings` on `PokemonNamespace` (`pokemon/namespace.py:113-247`).
Pokemon only; `docs/api-endpoints.md:33-36` records no listings for the other
five.

> **Review:** `ListingsResource[ListingT]` at `listings/` with a
> `get_listing(listing_id) -> ListingT` cannot be built, because the SDK
> refuses that endpoint on purpose rather than for want of code. The shipped
> design is three paragraphs of reasoning in `pokemon/listings.py:1-17` and
> `docs/api-endpoints.md:74-81`: `listings/` is every listing of every card,
> unbounded and growing, so there is no `total_count` that makes `sweep`
> terminate and no timestamp that makes a stored result honest;
> `listings/{id}` "went with the per-listing table it was the only reader
> of". The path the SDK actually serves is `cards/{id}/listings`
> (`pokemon/listings.py:64`), and what it stores is a snapshot keyed
> `(card_id, sort)` and replaced whole -- which is why listings have
> `discover` and `refresh` where every other resource has `sync`
> (`docs/resources.md:94`, "Listings are not synced").
>
> That also breaks the uniformity the generic buys: `ListingT` would be
> `PokemonListing`, but the only call that returns anything returns
> `ListingSnapshot | None`, which is a `PokemonModel` and not a
> `ListingEntity` at all.
>
> **Suggested alternative:** keep `listing_model` and the `Never` slot --
> they cost nothing and they say "this game has listings" in one place -- but
> let the generic resource be `ListingsResource[ListingT]` owning
> `cards/{id}/listings` with `get` / `discover` / `refresh`, which is
> `pokemon/listings.py` lifted into `core/` unchanged. Drop `get_listing` and
> `listings/` from the design, or record under *Missing resources* that
> `listings/` is refused for every game including Pokemon.

### Namespace class

```python
class Namespace[
    CardT:      CardEntity,
    ExpansionT: ExpansionEntity,
    ListingT:   ListingEntity,
    ProductT:   ProductEntity,
]:
    tcg:     ClassVar[TCG]
    version: ClassVar[str] = "v1"

    # Models, not resources. None means the API has no such endpoint.
    card_model:      ClassVar[type[CardEntity]]
    expansion_model: ClassVar[type[ExpansionEntity]]
    listing_model:   ClassVar[type[ListingEntity] | None] = None
    product_model:   ClassVar[type[ProductEntity] | None] = None

    def __init__(self, client: NamespaceHost) -> None:
        self.client      = client
        self._cards      = CardsResource(self, self.card_model)
        self._expansions = ExpansionsResource(self, self.expansion_model)
        self._listings   = ListingsResource(self, self.listing_model) if self.listing_model else None
        self._products   = ProductsResource(self, self.product_model) if self.product_model else None

    async def get_card(self, card_id: str, **opts) -> CardT:
        return await self._cards.get(card_id, **opts)

    async def get_listing(self, listing_id: str) -> ListingT:
        return await self._require(self._listings, "listings").get(listing_id)
```

```python
class MTGNamespace(Namespace[MTGCard, MTGExpansion, Never, MTGProduct]):
    tcg             = TCG.MTG
    card_model      = MTGCard
    expansion_model = MTGExpansion
    product_model   = MTGProduct
```

> **Review:** MTG is the wrong game for this example. `docs/api-endpoints.md:33`
> records no `sealed` for `magicthegathering`, there is no `MTGProduct` model
> anywhere in the tree, and MTG is in fact the game with the *fewest*
> endpoints (no card collection either). Written as above it would be the one
> namespace claiming a resource the API does not serve.
>
> **Suggested alternative:** make this `MTGNamespace[MTGCard, MTGExpansion,
> Never, Never]` with neither optional model set, and show `product_model` on
> One Piece, which has `OnePieceProduct` and a documented `sealed`
> (`docs/api-endpoints.md:169-171`). Riftbound is the open case: it has
> `GET /riftbound/v1/sealed/{id}` documented (`docs/api-endpoints.md:187`) and
> `sealed` in the availability table, but no `RiftboundProduct` model and no
> products resource, so it gains one under this design or stays `Never`
> deliberately.

> **Review:** this does not type-check as written. `ClassVar` cannot carry a
> type parameter, so `card_model: ClassVar[type[CardEntity]]` makes
> `CardsResource(self, self.card_model)` infer `CardsResource[CardEntity]`,
> and `get_card`'s `return await self._cards.get(...)` is then
> `CardEntity` where `CardT` was promised. Verified against this project's
> mypy config (`pyproject.toml`, `python_version = "3.12"`):
>
> ```
> error: Incompatible return value type (got "CardEntity", expected "CardT")
> error: Incompatible return value type (got "ListingEntity", expected "ListingT")
> ```
>
> Annotating `_cards: CardsResource[CardT]` at class level only moves the
> error to the construction (`Argument 2 ... expected "type[CardT]"`).
>
> **Suggested alternative:** keep the decision and type the model `ClassVar`s
> as `type[Any]`, with the instance annotations carrying the parameter:
>
> ```python
> card_model:    ClassVar[type[Any]]
> listing_model: ClassVar[type[Any] | None] = None
>
> _cards:    CardsResource[CardT]
> _listings: ListingsResource[ListingT] | None
> ```
>
> That combination checks clean, and it is the shape already in use --
> `cards_resource: ClassVar[type[ExpansionCardsResource[Any]]]` beside
> `_cards: ExpansionCardsResource[CardT]` (`core/namespace.py:232,239`).
>
> The `Never` half does work: mypy accepts `Never` against a bounded
> parameter, and `await mtg.get_listing("x")` reveals `Never` at the call
> site. Note what that means in practice -- mypy treats the call as not
> returning, so everything after it reads as unreachable rather than as an
> error on the call itself.
>
> The `TYPE_CHECKING` search stubs are unaffected and still required. All
> fourteen of them stay (`pokemon/namespace.py:76-99` and the five others),
> because `**params: Unpack[CardParamsT]` is still illegal; and a game that
> sets `product_model` still needs a third stub, as Pokemon and One Piece
> already write.

#### Notes

- **Resources and models are kept apart.** Resources need the client's storage
  and HTTP at runtime, so they're per-instance attributes. Models are the class
  variables.
- **The model is passed explicitly.** A type parameter isn't available at
  runtime, so `CardsResource[PokemonCard]` alone can't tell the resource what to
  validate into.
- **The generic type parameters keep return types precise.**
  `client.mtg.get_card()` is typed as returning `MTGCard`, not `CardEntity`.
  `Never` marks a resource the game doesn't have, matching `None` at runtime.
- **Resource attributes are underscored** (`_cards`, `_listings`, ...). Only the
  namespace uses them, and a public `cards` would give EUs a second way in
  besides the flat methods.

### Missing resources

A `None` resource means the namespace doesn't serve that endpoint. For example,
`/magicthegathering/` has no `listings/`, so `client.mtg.get_listing(...)`
raises `UnsupportedResourceError`:

- **Raised before any request,** so it costs no credits.
- **Carries `tcg` and `resource` as attributes,** like the other errors.

`UnsupportedResourceError` does not exist yet; it is new work in
`errors.py`, under `LibraryError` beside `UnsupportedLanguageError`.

**Trade-off:** every game shows every method in autocompletion, so the mistake
shows up only when the code runs. This was chosen over per-resource method
classes (such as `ListingMethods`, inherited only by games with listings), to
keep a single namespace class with no multiple inheritance.

### Clients

The client is the outermost layer EUs use. Namespace methods are the only call
sites.

```
Scrydex.pokemon.get_card()   ─┐
PokemonClient.get_card()     ─┴→ PokemonNamespace.get_card() → CardsResource.get()
Scrydex.mtg.get_card()          → MTGNamespace.get_card()     → CardsResource.get()
```

- **`Scrydex`** holds one instance of each namespace (`.pokemon`, `.mtg`, ...).
- **`PokemonClient`** inherits from its namespace, so it has no forwarding
  methods of its own:

```python
class PokemonClient(BaseClient, PokemonNamespace):
    """A client for Pokémon only."""

    def __init__(self, config: ScrydexConfig | None = None) -> None:
        BaseClient.__init__(self, config)               # storage and HTTP first
        PokemonNamespace.__init__(self, client=self)    # its namespace is itself
```

- **`PokemonClient().pokemon` doesn't exist.** The client is the namespace.
- **`NamespaceHost`** is a `Protocol` listing exactly what a namespace needs from
  a client (HTTP, storage, plan, config). `BaseClient` satisfies it, which makes
  "the client is itself" a checked contract.
- **The two `__init__`s are called explicitly,** so the namespace builds its
  resources against storage that already exists.
- **Client and namespace attribute names must not overlap.** A test checks that
  `BaseClient` and `Namespace` share no names.

> **Review:** the shape is already shipped as `TCGClient`
> (`core/client.py:644-669`), and `PokemonClient(TCGClient, PokemonNamespace)`
> is the whole of `pokemon/client.py`. `TCGClient` names the namespace half as
> `_namespace_base` and writes the two-step `__init__` once; spelling the two
> calls out on each of the six game clients, as the block above does, copies
> it six times. `_namespace_base` exists for a stated reason -- "the two
> `__init__` signatures differ, so neither half can call the other
> cooperatively, and reading the namespace off this class's own MRO would
> pick `BaseClient`" -- which the explicit form does not remove, it just
> hard-codes the answer per game.
>
> **Suggested alternative:** keep `TCGClient`, and let this item be
> "`TCGClient` inherits `Namespace` instead of `BaseNamespace`". Note that
> `TCGClient` then subclasses a four-parameter generic, so it needs
> `Namespace[Any, Any, Any, Any]` or no parameters at all, and it will carry
> card methods against models it never declares -- harmless because nothing
> instantiates `TCGClient` directly, but it is the one `BaseNamespace`
> subclass that is not a game.

**The overlap is already zero and already tested.** Measured on the current
tree, `BaseClient`'s names are `_config`, `_default_config`, `_http`,
`_mark_stale`, `_namespace_map`, `_open_session`, `_open_storage`,
`_read_plan`, `_require_events`, `_webhooks`, `account`, `close`, `dispatch`,
`event`, `images`, `parse`, `plan`, `require`, `run`, `start`, `storage`; the
intersection with `BaseNamespace`, `CardNamespace`, `ProductNamespace` and
`PokemonNamespace` is empty in all four cases.
`tests/unit/core/test_tcg_clients.py:89-130` already asserts both halves
arrive on every one of the six clients.

**What `NamespaceHost` has to list.** Every read of the client from a
namespace or a resource, which is the whole protocol:

| Member | Read by |
|---|---|
| `_http: ScrydexHTTP \| None` | `core/namespace.py:185,195`; `core/cards.py:437,442`; `core/expansions.py:262,267`; `core/products.py:345`; `core/resource.py:101`; `account/namespace.py:67,70` |
| `_storage: ScrydexStorage` | `core/namespace.py:168,172,196`; `core/resource.py:50`; and via the resource, `core/collection.py:133,172,173` |
| `_storage.connection` | `core/namespace.py:248`, to build the repository |
| `_config: ScrydexConfig` | `core/namespace.py:169,246` (`storage.endpoint_ttl`, `storage.entity_ttl`); `core/resource.py:70` (`storage.enabled`) |
| `plan: Plan \| None` | `core/cards.py:103` |
| `require(*features)` | `core/cards.py:225,279` |
| `_read_plan()` | `core/namespace.py:193` |

Seven members, and `AccountNamespace` (`account/namespace.py:31`) reads the
first of them while being no `BaseNamespace` at all -- so either it satisfies
`NamespaceHost` too, or it stays outside the protocol deliberately.

### Docstrings

- **Namespace methods** carry the full EU-facing NumPy docstring, because both
  `Scrydex.pokemon` and `PokemonClient` show it in the editor.
- **Resource methods** carry a short maintainer docstring about *how* they work
  (for example, "storage first, then `fetch`"). They don't repeat the EU-facing
  parameter text.

---

## Related issues

Problems in these four layers found while reviewing the design, each one
inside its scope.

### A resource's storage reads live in the game package

`ProductsResource` and `PokemonListingsResource` are in `core/` and
`pokemon/`, but every row they read or write goes through a method that
only exists on a game's repository subclass -- `upsert_product`,
`get_product`, `count_products`, `search_products`,
`get_expansion_products`, `product_is_fresh`, `upsert_snapshot`,
`get_snapshot`, `stale_snapshots`. `storage/` therefore cannot see its own
product tables, which is why `StorageManager` prunes and reindexes cards and
expansions and nothing else: *"A products or listings body is read by each
game's own repository, which storage cannot import, so it is neither pruned
nor reindexed"* (`storage/manager.py:48-58`). The retrieval contract is
shared and the persistence under it is not. Fixing this is the same change
as *Commit 6*'s `ProductRepository[ProductT]`, and it is the reason to do
it: with the product half in `storage/`, `_ENTITIES` can route product
bodies and `prune` stops leaving them behind.

### `sweep` reads three private members off the resource it is handed

`core/collection.py:118,133,140,172` reads `resource._namespace`,
`resource._storage` and `resource.path`. It is a module function taking a
`BaseResource`, which is a method with the receiver spelled out -- it is
called from exactly three places, all of them resources
(`core/cards.py:281`, `core/expansions.py:163`, `core/products.py:126`), and
nothing else can ever call it meaningfully. Making it
`BaseResource._sweep_pages` deletes three cross-class private reads. Covered
by *Commit 2*.

### The namespace is a pass-through for storage and config

`BaseNamespace.__init__` reads `client._config.storage.entity_ttl` and
`client._storage.connection` to build the repository
(`core/namespace.py:242-252`), then every resource re-reads the same two
through the namespace (`core/resource.py:47-51`). The namespace does not
decide anything about either -- it converts a `timedelta | None` to a float
and hands the connection on. The rule in the Overview says a namespace owns
"its game: path prefix, API version, the resources it serves"; the TTL and
the connection are the runtime's, and a resource given a `NamespaceHost`
could read them itself. Worth folding into *Commit 5*, where the protocol is
written.

### `BaseClient` reaches into a namespace's repository

`BaseClient._mark_stale` (`core/client.py:415-430`) finds the namespace for
an event's game, then `getattr(namespace, "repository", None)` and calls
`repository.mark_stale(...)` on it. The client is reaching two layers down
past the namespace and the resources into the cards table. Both halves of
that transaction are card-shaped (`{p}_cards.includes_*` and the coverage
flags), so it belongs on the cards resource as `mark_stale(expansion_ids,
**includes)`, with the namespace forwarding -- which is also what the
repository split needs, since after it there is no one `repository`
attribute to `getattr`. Fold into *Commit 6*.

### Every client builds six namespaces eagerly

`Scrydex.__init__` and `LocalScrydex.__init__` construct all six namespaces
(`clients/unified.py:44-49`, `clients/local.py:74-79`), and each namespace's
`__init__` builds a repository and two or three resources. A caller who
touches only `client.pokemon` still pays for eighteen-odd objects and six
repository constructions. `BaseClient.account` and `BaseClient.images` are
both `cached_property` for exactly this reason
(`core/client.py:174,246`) -- *"a caller who never touches images never
creates the folder"* -- so the pattern is already in the codebase and the
namespaces are the one place it is not used. It also makes
`_namespace_map`'s `vars(self)` scan (`core/client.py:448`) exact rather
than incidental: a `cached_property` namespace is absent from `vars` until
used, which that method relies on being present. Not part of this doc's
scope; listed because the `Namespace.__init__` in *Commit 4* is the moment
the construction cost is being rewritten anyway.

---

## Migration

Ordered so each step leaves `pytest tests/unit` green (1958 tests today) and
`mypy` at its one pre-existing error (`storage/migrations/runner.py:41`).
The groups are commits; items inside a group land together.

**Commit 1 -- renames and public members, no behaviour.**

- [ ] Rename `BaseNamespace` to `Namespace`, keeping `CardNamespace` and
      `ProductNamespace` where they are. Update
      `core/__init__.py.__all__`, `docs/architecture.md:88-91,189-190`,
      and the `test_withdrawn_from_the_root` parameter list
      (`tests/unit/test_surface.py:155-171`), which asserts
      `CardNamespace` is absent from the root `__all__`.
- [ ] Make the namespace members public: `namespace.url`,
      `namespace.request`, `namespace.language_path`, `namespace.client`.
      Fifteen call sites, listed in *Before -> Problems*. **`client.storage`
      is taken:** `BaseClient.storage` is already the public
      `StorageManager` (`core/client.py:89-94,114`), so `_storage`
      (`ScrydexStorage`) needs another name -- `client.db`, or leave it
      underscored. `client.config` and `client.http` are free.
- [ ] Update `tests/unit/core/test_tcg_clients.py:106-130`, which reads
      `client._config`, `client._storage`, `client._url` and
      `client._cards._url` directly.

**Commit 2 -- lift the shared resource machinery.**

- [ ] Pull `fetch`, the page walk, `limit`, the plan hook, the storage
      reads and writes, `max_age` and the coverage rows onto `BaseResource`,
      with hook points for the three per-resource differences recorded under
      *Resources*. `sweep` (`core/collection.py`) becomes a method rather
      than a module function, which removes `resource._namespace` and
      `resource._storage` as cross-class reads.
- [ ] Lift `_expansion_url` to `BaseResource.expansion_url()`, deleting the
      copy in `core/products.py:215-231`. Assert the scope strings are
      byte-identical: a changed string orphans live coverage rows.

**Commit 3 -- fold `ExpansionCardsResource` down.**

- [ ] Move `get_by_expansion` and `fetch_by_expansion` into `CardsResource`
      and delete `ExpansionCardsResource`. Every game's cards resource
      already subclasses it, so no game loses a method. Update
      `core/cards.py.__all__`, `core/__init__.py.__all__`, the six
      `<game>/cards.py` base classes, `tests/unit/core/test_cards.py`,
      `docs/architecture.md:91`, `docs/resources.md`.
- [ ] See the Review note under *Expansion cards* before moving anything
      into `ExpansionsResource`.

**Commit 4 -- the generic namespace.** (Must land together: the models, the
generic and the subclass removal are one type-level change.)

- [ ] Fold `CardNamespace` into `Namespace`, with `card_model` and
      `expansion_model` replacing `repository_cls`, `cards_resource` and
      `expansions_resource`.
- [ ] Fold `ProductNamespace` into `Namespace` behind `product_model`,
      and delete the mixin. `ProductNamespace.sync_catalog`'s
      `super()` trick (`core/namespace.py:1077-1085`, with its
      `type: ignore[misc]`) goes with it. Update
      `tests/unit/pokemon/test_languages.py`.
- [ ] Make `Namespace` generic over the four models -- see the Review note
      under *Namespace class* for the `ClassVar` form that type-checks.
- [ ] Remove the fourteen per-game resource subclasses, carrying the
      `_repository` narrowing into a type parameter. Update each
      `<game>/__init__.py.__all__`, `tests/support/cases.py`,
      `tests/integration/conftest.py`, `tests/integration/test_refresh.py`,
      `tests/unit/storage/test_repositories.py`,
      `docs/architecture.md:224` (the naming table names
      `PokemonCardsResource`), `docs/models.md`, `docs/resources.md:166-229`.
- [ ] Add `UnsupportedResourceError` to `errors.py` under `LibraryError`,
      and to the root `__all__` and `docs/errors.md`.
- [ ] Make `sync_catalog` sync every non-`None` resource, expansions first.
      `SyncResult` is a three-field `NamedTuple` (`lib/sync.py:11`) and is
      unpacked as `cards, expansions, products` in docstrings and tests, so
      adding a fourth count is a breaking change to that shape. Decide
      whether listings are counted at all -- they have no sync, see
      `docs/resources.md:94`.

**Commit 5 -- `NamespaceHost`.**

- [ ] Add the `Protocol` with the seven members tabulated under *Clients*.
      Decide whether `AccountNamespace` satisfies it.
- [ ] Point `TCGClient` at `Namespace`, and keep `_namespace_base` -- see
      the Review note under *Clients*. No client gains or loses a method,
      so this commit is type-level only.

**Commit 6 -- the repository split.** (Separate commit, and the riskiest:
it is the only one that touches stored data's read path.)

- [ ] Split `EntityRepository[CardT, ExpansionT]` per resource, handling the
      two cross-table expansion writes, the page transaction and
      `StorageManager._entities` as recorded under *Repositories*.
- [ ] Extract the duplicated product half of `pokemon/repository.py` and
      `one_piece/repository.py` into a shared `ProductRepository[ProductT]`
      in `storage/repositories/`, which is the same 67 lines twice today.
- [ ] Update `storage/repositories/__init__.py.__all__`,
      `storage/__init__.py.__all__`, `tests/unit/storage/test_repositories.py`,
      `test_coverage.py`, `test_schema.py`, `test_entities.py`,
      `docs/cache.md`, `docs/testing.md`.

**Commit 7 -- docs.**

- [ ] Move EU-facing docstrings to the namespace methods. Shorten resource
      docstrings.
- [ ] ~~Verify the real API path names for One Piece and Riftbound.~~ Done:
      `onepiece` and `riftbound`, confirmed against `lib/tcgs.py:21-26` and
      `docs/api-endpoints.md:164,183`.
- [ ] Supersede `.local/branches/catalog-namespace/notes.md` (that is the
      path; there is no `catalog-namespace.md`). Its *rename* isn't needed
      now, but its arguments against splitting the repository and against
      grouping `expansions/{id}/cards` with expansions are not superseded by
      anything here -- answer them or cite them.
- [ ] Rewrite `docs/resources.md:166-229` ("Resource classes", "What a
      resource declares") and `docs/architecture.md:80-99,189-190,219-228`.
      `docs/queries.md` names `CardNamespace` and `ProductNamespace`;
      `docs/api-endpoints.md` names `CardNamespace`.
- [ ] Regenerate the `graft/` cards for every renamed symbol (22 files
      mention the four names).