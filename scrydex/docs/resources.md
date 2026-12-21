# Resources

A resource is one endpoint family of one game namespace: the Pokémon cards
resource, the One Piece expansions resource. It holds the paths, the model
and the storage reads for that family and borrows the runtime — config,
session, storage, plan — from the namespace it is bound to.

**A resource is not the caller's object.** Nothing public returns one, and
there are no `client.pokemon.cards` resource attributes. A namespace holds
its resources privately and publishes flat methods over them:
`client.pokemon.get_card`, `get_all_cards`, `get_expansion_cards`,
`get_expansion`, `get_all_expansions`, and the three `sync_` calls beside
them —
`sync_cards`, `sync_expansions` and `sync_catalog` — plus `get_listings`,
`discover_listings` and `refresh_listings` on Pokémon, whose API alone
serves listings, plus `get_product`, `get_all_products`,
`get_expansion_products` and `sync_products` on Pokémon and One Piece, the
two games whose API serves sealed products. The methods are documented on
`Namespace` and `PokemonNamespace`; this document is about the layer
under them.

## The retrieval contract

Two methods per family, and the whole difference between them is whether
bytes the account has already paid for may answer. A third,
`search_cards`, narrows the collection instead of naming a record; it has
its own document, [queries.md](queries.md).

| Method | Storage read | API request | Write | Returns |
|---|---|---|---|---|
| `get(id)` | Yes | Only on a miss | Yes | The record |
| `sync(id=...)` | No | Always | Yes | How many written |
| `sync(id=..., max_age=...)` | The row's age only | Only if older | Yes | How many written |
| `fetch(id)` | No | Always, and never replays a body | Yes | The record |
| `fetch(id, stored_ok=True)` | The response body only | On a miss | Yes | The record |

```python
# Default path. A credit the first time and nothing afterwards.
card = await client.pokemon.get_card("base1-4")

# Current data, whatever is stored. One credit, every time, and a count
# back rather than the card -- the `get_card` after it reads the new row
# for free.
await client.pokemon.sync_cards(card_id="base1-4")

# The same, unless the row is less than a day old. Then it costs
# nothing and returns 0.
await client.pokemon.sync_cards(card_id="base1-4", max_age=timedelta(days=1))
```

`sync_` is a **database-required** call: it writes rows and returns a count
rather than the records, so a client configured with
`storage.enabled=False` has nothing on disk to put what it would buy into
and raises `StorageRequiredError` before spending anything. Its in-memory
database is not a substitute: a count of rows nothing will read back is not
what the call is for. A `LocalScrydex` has the database and not the API, and
raises `LocalOnlyError` instead.

### One sync per resource, scoped by an ID

There is **one `sync_` per resource, not one per retrieval**, and **no `get_`
takes `refresh=` any more**. The five retrievals and the three syncs do not
line up one to one, deliberately: what differs between "sync this card" and
"sync this expansion's cards" is which path is asked for, not what the call
does with the answer.

| Sync | Scope | Credits | Returns |
|---|---|---|---|
| `sync_cards(card_id=...)` | one card | 1 | `1`, or `0` under `max_age` |
| `sync_cards(expansion_id=...)` | one expansion's cards | one a page | cards written |
| `sync_cards()` | the whole catalogue | `ceil(n / 100)` | cards written |
| `sync_expansions(expansion_id=...)` | one expansion | 1 | `1`, or `0` |
| `sync_expansions()` | every expansion | one a page | expansions written |
| `sync_products(product_id=...)` | one product | 1 | `1`, or `0` |
| `sync_products(expansion_id=...)` | one expansion's products | one a page | products written |
| `sync_products()` | every product | one a page | products written |
| `sync_catalog(expansion_id=...)` | all three, one expansion | the sum | `SyncResult` |
| `sync_catalog()` | all three, whole namespace | the sum | `SyncResult` |

`card_id` and `expansion_id` are mutually exclusive; passing both raises
`ValueError` rather than letting one silently win. `max_age` is on every
one of them and defaults to `None`, which always buys.

`sync_catalog` returns a `SyncResult`, a `NamedTuple` of
`(cards, expansions, products)` — readable as `result.cards` and unpackable
as a tuple. `products` is `0` on the four games the API serves none for.
Expansions are bought before cards, so a bad `expansion_id` raises
`NotFoundError` at one credit rather than part way through a credit-a-page
walk.

No sync streams: each record is counted as it is written and dropped, so a
catalogue of any size costs one page of memory.

### Listings are not synced

Listings have no `sync_`, and the reason is in the module docstring of
`scrydex.pokemon.listings`. Every other resource is bounded by what a
publisher releases; listings come from sellers, there is no `total_count`
that makes the stored ones the whole of them, and a listing's value is what
it says about right now. So a listing is never stored on its own. What is
stored is a **snapshot**: the top *n* listings of one card under one
`ListingSort`, bought in one go and replaced whole, which is the only shape
that can carry an honest timestamp.

| Method | Credits | Returns |
|---|---|---|
| `get_listings(card_id, sort)` | 0 — reads the database only | `ListingSnapshot \| None` |
| `discover_listings(card_id=, sort=, n=)` | one per hundred | `None` |
| `refresh_listings(card_id=, max_age=, max_snapshots=)` | one per hundred, per snapshot | snapshots replaced |

`get_listings` never falls through to the API, so `None` means *no
snapshot* rather than a stale one — and the two want different calls.
`refresh_listings` replays each snapshot's own stored query, sort and size
included, and discovers nothing: a card nobody has asked about once is a
card it spends nothing on. `max_snapshots` caps the snapshots and not their
size, and a return equal to the cap means stale snapshots were left behind.

The `orderBy` each `ListingSort` maps to is **unconfirmed** — see
[api-endpoints.md](api-endpoints.md) and `ListingSort.order_by`.

Rules:
Rules:

- **`get()` is the recommended method**, and it is what every public
  namespace method calls. It is the one that does not pay twice for the
  same data.
- **`get()` reads the entity row, not the response.** A card has its own row
  keyed by its own id, derived from whatever body carried it — which is how a
  card that arrived inside a collection page is found by a single-card
  lookup. See [cache.md](cache.md#entity-rows).
- **`fetch()` is where the request is made**, and `stored_ok` is what lets it
  replay a body instead of buying one. `get()` passes `stored_ok=True`: a
  `get()` whose entity row is missing can still be answered by the response
  body that row should have been derived from, for nothing. `sync()`
  passes `stored_ok=False`, which is what makes it cost a credit every
  time.
- **There is no `fallback=False` and no `get()` that returns `None`.** A
  record neither storage nor the API has is `NotFoundError`. The client that
  answers only from storage is `LocalScrydex`, a client and not a keyword —
  see [clients.md](clients.md) — and there it is `NotFoundError` for a record
  the database does not hold and `LocalOnlyError` for anything only the API
  could have provided.
- **The body is stored before the model sees it.** `Namespace._request`
  commits the bytes in their own transaction ahead of any validation, so a
  payload the models reject is not a credit lost: `stored_ok` lets a later
  call re-read it rather than pay again.
- **The plan is checked before the request is sent.** `_wanted` turns the
  `pop_reports`, `raw_prices` and `graded_prices` keywords into `Feature`
  values and `BaseClient.require` raises `PlanAccessError` on them, so a
  refusal costs nothing. Asking for nothing sends nothing.
- Every card resource in every game behaves identically. A caller who has
  learned Pokémon cards has learned MTG cards.

An expired row is a miss, not an error. `storage.entity_ttl` expires entity
rows and `storage.endpoint_ttl` expires stored bodies; both default to
forever, which is what keeps a filled database free. See
[config.md](config.md#options).

### Why not discord.py semantics

The naming resembles discord.py, where `get()` is synchronous and
cache-only. That contract depends on a gateway keeping an in-memory cache
populated, which this SDK has no equivalent of. `get()` here is async and
may spend a credit; `LocalScrydex` is the client that cannot.

## Resource classes

Five classes, in `src/scrydex/core/`. A resource is generic over the
namespace's model and is built rather than subclassed: the namespace passes
`card_model`, `expansion_model` or `product_model` to the constructor,
because a type parameter is not there at runtime for a resource to read its
model off. That type parameter is what makes `get` on Pokémon's cards
return a `PokemonCard` rather than a `BaseModel`.

| Class | Adds | Where |
|---|---|---|
| `BaseResource[ModelT]` | the namespace binding, `_url`, and the retrieval contract itself: `get`, `fetch`, `get_all`, `fetch_all`, `search`, `sync`, and the page walk | `core/resource.py` |
| `ExpansionScopedResource[ModelT]` | `expansion_url`, for a family served under `expansions/{id}/` as well | `core/resource.py` |
| `CardsResource[CardT]` | `PATH = "cards"`, the `CardRepository` binding, `mark_stale`, `get_by_expansion`, `fetch_by_expansion` | `core/cards.py` |
| `ExpansionsResource[ExpansionT]` | `PATH = "expansions"` and the `ExpansionRepository` binding | `core/expansions.py` |
| `ProductsResource[ProductT]` | `PATH = "sealed"`, the `ProductRepository` binding, `get_by_expansion`, `fetch_by_expansion` | `core/products.py` |

So a namespace builds its resources, and there is no class per game:

```python
self._cards      = CardsResource(self, self.card_model)
self._expansions = ExpansionsResource(self, self.expansion_model)
self._products   = (
    ProductsResource(self, self.product_model)
    if self.product_model is not None else None
)
```

All six games serve `expansions/{id}/cards`, so its two reads sit on
`CardsResource` itself rather than on a variant subclass, a mixin or a
flag. A game the API did not serve it for would need that distinction
back; none exists yet, so nothing provides for one.

Sealed products are served for two games and read the same way for both, so
`ProductsResource` is written once and built only where `product_model` is
set — Pokémon and One Piece. A namespace leaving it unset has no products
resource, and every product call on it raises `UnsupportedResourceError`
before anything is spent.

Listings are the one family that shares neither contract: they are stored
as snapshots rather than as rows, and the API serves them for Pokémon
alone. `PokemonListingsResource` therefore subclasses `BaseResource`
directly, declares `PATH = "listings"`, and writes its own `get`
(`pokemon/listings.py`).

There is no `PriceHistoryResource`. The endpoint needs the Growth plan, so
it cannot be built or captured at all — unreachable rather than deferred.

## What a resource declares

The class attributes of one endpoint family, declared once on the core
class because there is no per-game subclass to declare them on:

```python
class CardsResource[CardT: CardEntity](ExpansionScopedResource[CardT]):
    PATH = "cards"                     # the segment below the namespace's
    ENTITY = "card"                    # what one record is called, in messages
    NESTED = ("expansion",)            # payload keys holding a record of their own
    INCLUDE = "prices,pop_reports"     # the `include` every request here carries
    COLUMN = "cards.data"              # what a stored search compiles against
    ROUTES_LOCAL = True                # a `local=None` search may take the database
    LOCAL_COMPLETE = True              # a local walk read to its end covers the match
```

The model is not among them, being a constructor argument rather than a
declaration. Everything else is derived or inherited. The namespace path
and API version come from the namespace (`Namespace._url` builds
`/{tcg}/{version}/...`), the repository each resource builds for itself on
the host beneath its namespace, the credit cost is one per request for
every endpoint alike, and what a plan must reach is decided per *call* from
the three `include` keywords rather than declared per resource — the card
endpoints ask for every `include` the API serves, because they are free, so
a resource cannot know in advance what a caller will need back.

There is no `tier` declaration and no `CacheTier`. Expiry is two config
values, one for bodies and one for entity rows, and not a property of the
resource — see [cache.md](cache.md).

## Collections

Collections are swept, not paged by the caller. `page` and `page_size` are
not parameters of anything public: `_sweep` walks from page 1 at
`page_size=100`, the API's maximum and its default, until it holds
`total_count` records.

```python
async for card in client.pokemon.get_all_cards(limit=500):
    ...

cards = await client.pokemon.get_expansion_cards("base1")
```

- **A credit per page, whatever the page holds.** A catalogue of *n* cards
  costs `ceil(n / 100)` credits the first time it is walked. `limit` is the
  only thing that bounds that spend, and `None` — the default — does not
  bound it. A `limit` below 1 is a `ValueError`: it would buy a page and
  yield nothing out of it.
- **Pages are bought whole and `limit` caps only what the caller is
  handed.** A limit of 101 buys 200 cards, yields 101 and stores all 200, so
  a later walk reaching the rest replays a page it has already paid for.
- **The whole catalogue streams; one expansion is returned whole.** Tens of
  thousands of cards is an `AsyncIterator`, a few hundred is a `list`. The
  namespace methods over them are `def`, not `async def` — the async
  iterator *is* the return value, there is nothing to await.
- **All of storage or all of the API, never a mix.** Paging is offset-based
  over the whole collection, so cards already present sit inside pages that
  still have to be paid for: a partly held collection is no cheaper than an
  unheld one. `get_all` therefore asks coverage one question — is this
  collection complete, carrying what was asked for? — and either serves
  every row from storage or sweeps.
- **A page already bought is replayed for free.** Each page goes through
  `_request` like a record, so a sweep interrupted by a validation failure
  resumes at no cost.
- **An unrecognised parameter cannot be sent**, because no method here
  takes a `**params` to send it with. The API ignores a query parameter it
  does not recognise and serves the unfiltered page at full cost, so a typo
  forwarded hopefully would return a plausible answer to the wrong question.
  A misspelled keyword is a `TypeError` raised by Python before a request
  object exists, which is the strongest form of "never sent" available and
  costs no code.
- **The one `**params` in the SDK is the namespaces' `search_*`**, and it
  is not a parameter forwarder: every keyword is resolved against the model
  before anything is built, and one that resolves against nothing is a
  `QueryError` — so the guarantee above holds there too, bought by a
  different check. See [queries.md](queries.md#fields).

Search is the gap this leaves. No `q`, `orderBy`, `select` or `page_size`
reaches a caller, and that design is open in
`docs/proposals/search-proposals.md`.

### Coverage, and why `get_all` can trust storage

A sweep writes a `scrydex_coverage` row only when it held the whole
collection — `held >= response.total_count`. A walk cut short by `limit`
leaves its rows behind without leaving them passing for the whole, and a
table filled by card sweeps alone does not answer for the expansion
collection either, because rows arriving that way carry no coverage row.
That is what stops a well-stocked table from passing for a complete one.

Completeness is then derived rather than stored: `CoverageRepository`
compares the row's `record_count` against the rows actually counted. A
stored flag could disagree with the data it describes; a comparison cannot.
The row is keyed by game, resource and expansion, so a collection the
caller names by set is asked about by set. See
[cache.md](cache.md#coverage).

The three `include` keywords are the one thing not answered by the count.
The row records which of them the *plan* served the sweep, because a card
nobody has graded carries no graded prices on any plan and no count of rows
could tell that apart from a set swept without them — so a
`graded_prices=True` read would re-sweep for ever. `held` is therefore
counted without regard to what a row carries, and the flag answers for the
feature.

Listings get no coverage row and read none. A coverage row is a claim that
the database holds all `n` of something, and no listing collection can
satisfy it: it grows with every sale. A snapshot's `updated_at` is the claim
made instead, and it holds for the whole row because the whole row was
bought at once.

## Implementation

A resource is thin. The whole of a record retrieval, in order:

1. Turn the `include` keywords into features and `require` them — raises
   `PlanAccessError` here, before anything is sent.
2. `get` only: read the entity row, filtered by what was asked for. Return
   it on a hit. A *collection* read is not filtered that way — see
   Coverage below.
3. `_request` the path: replay a stored body when `stored_ok`, otherwise
   read the plan, send, and commit the bytes in their own transaction.
4. `stamp` the record with the response's `fetched_at`, and the expansion
   embedded in a card with the same moment.
5. Validate into the model.
6. Upsert the entity row.

Steps 1, 4, 5 and 6 are the resource's; step 3 is
`Namespace._request`,
which every credit in the SDK is spent through. A collection is the same
list with step 2 asking coverage instead of a row, and steps 3 to 6 per
page.

| Piece | Where |
|---|---|
| The namespace binding and `_url` | `BaseResource` |
| Steps 1 to 6 for a card | `CardsResource.get`, `.fetch` |
| The page walk, and the coverage row at the end of it | `CardsResource._sweep` |
| Catalogue: coverage, then storage or the sweep | `CardsResource.get_all`, `.fetch_all` |
| `expansions/{id}/cards`, and its own coverage row | `CardsResource.get_by_expansion`, `.fetch_by_expansion` |
| The same six steps for an expansion | `ExpansionsResource` |
| The same six steps for a sealed product, where a game serves them | `ProductsResource` |
| Listings, stored as snapshots rather than rows | `pokemon/listings.py` |
| The one request funnel | `Namespace._request` |

Two details worth stating because they are not obvious from the step list:

- **The body is committed before validation and in its own transaction**, so
  the bytes survive a model that rejects them. The entity row is written
  after, in a second transaction, which is why `reindex()` exists: the
  bodies are authoritative and the rows are repairable from them.
- **`stamp` is why a round trip through storage is exact.** `fetched_at` is
  the SDK's own field and the response is the only thing that knows it, so
  it is written onto the record *before* validation: a replayed body is as
  old as the day it was paid for, not as old as the moment a model happened
  to be built from it. `stamp(record, "expansion")` stamps the embedded
  expansion with the same moment, because that expansion is exactly as old
  as the card that carried it. The expansion then rides along into its own
  table on the same `upsert_card` — free, and on a game the API serves no
  expansion collection for, the only way an expansion is ever stored. It
  stays inline in the card's payload as well; nothing is lifted out and
  re-inlined, so there is one validation path and one model whichever route
  found the record.

## Language variants

Pokémon paths accept an optional language segment, documented in
[api-endpoints.md](api-endpoints.md), and **the syncs send one on request**.
`sync_catalog`, `sync_cards` and `sync_expansions` take a `language=`, and
nothing else does: a language is how a caller scopes what it *buys*, and the
reads prefer whatever the database holds either way. No config option
carries one, so a client is not pinned to a language.

It lives on the call rather than on a resource of its own, and it is one
path segment rather than a parameter, so it falls into the request key and
the coverage scope without either being told about it — an English card and
a Japanese card are two stored bodies, and `/pokemon/v1/ja/cards` is a swept
collection that leaves `/pokemon/v1/cards` unswept.

Which languages a game serves is `Namespace.languages`, declared as the
shared `scrydex.lib` codes. It is empty everywhere but Pokémon, which serves
`en` and `ja`, so every other namespace refuses every language with
`UnsupportedLanguageError` — raised locally, before a credit is spent. A
caller passes its own game's `Language` or `LanguageCode` and the member
*name* is what resolves, so the six games' separate copies of each enum all
reach the same segment, and a language a game has cards in is not thereby
a language it has a path for.

Sealed products are not language-scoped. The segment was only ever observed
on `cards` and `expansions`, so a language-scoped `sync_catalog` buys the
whole product collection; record the answer in
[api-endpoints.md](api-endpoints.md) when someone calls
`/pokemon/v1/en/sealed`.
