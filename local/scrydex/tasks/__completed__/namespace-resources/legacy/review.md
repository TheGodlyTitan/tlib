# Review: `namespace-resources`

Reviewed against the working tree on branch `domain-namespace` at `351c7e8`.
Baseline for every claim below: `pytest tests/unit` is **1958 passed**, and
`mypy` reports **one** pre-existing error (`storage/migrations/runner.py:41`,
unrelated). No code was changed.

Everything is verified against the source unless marked *(inferred)*.

---

## 1. Confirmed

### Class hierarchy

| Doc claim | Code |
|---|---|
| `BaseNamespace` → `CardNamespace` → game namespaces | `core/namespace.py:52`, `:203`; `pokemon/namespace.py:32`, `lorcana/namespace.py:25`, `mtg/namespace.py:25`, `gundam/namespace.py:25`, `one_piece/namespace.py:27`, `riftbound/namespace.py:34` |
| `CardNamespace[CardT, ExpansionT]` holds the cards + expansions methods and `sync_catalog` | `core/namespace.py:203-842` — `get_card`, `get_all_cards`, `search_cards`, `get_expansion_cards`, `get_expansion`, `get_all_expansions`, `search_expansions`, `sync_cards`, `sync_expansions`, `sync_catalog` |
| `BaseResource` → `CardsResource[CardT]` → `ExpansionCardsResource[CardT]` | `core/resource.py:33`, `core/cards.py:63`, `core/cards.py:727` |
| `CardsResource.path = "cards"`, `ExpansionsResource.path = "expansions"` | `core/cards.py:79`, `core/expansions.py:62` |
| `ExpansionCardsResource` adds `expansions/{id}/cards` | `core/cards.py:735` `get_by_expansion`, `:806` `fetch_by_expansion` |
| `BaseResource` → `ExpansionsResource[ExpansionT]` | `core/expansions.py:43` |
| The example `LorcanaNamespace` declaring `tcg`, `repository_cls`, `cards_resource`, `expansions_resource` | `lorcana/namespace.py:25,38-41` — verbatim |

### The shared repository

`EntityRepository[CardT, ExpansionT]` (`storage/repositories/entities.py:158`)
serves both resources, as claimed. All six games subclass it
(`<game>/repository.py`), and `CardNamespace.__init__`
(`core/namespace.py:242-252`) builds exactly one, which
`BaseResource.__init__` (`core/resource.py:51`) then hands to every resource.

### Per-game resource subclasses

Fourteen of them, and every one sets `model`:

| File | Class | Sets |
|---|---|---|
| `pokemon/cards.py:17` | `PokemonCardsResource` | `model = PokemonCard` |
| `pokemon/expansions.py:17` | `PokemonExpansionsResource` | `model = PokemonExpansion` |
| `pokemon/products.py:17` | `PokemonProductsResource` | `model = PokemonProduct` |
| `lorcana/cards.py:17`, `lorcana/expansions.py:17` | | |
| `mtg/cards.py:17`, `mtg/expansions.py:17` | | |
| `one_piece/cards.py:17`, `:expansions.py:17`, `:products.py:17` | | |
| `gundam/cards.py:17`, `gundam/expansions.py:17` | | |
| `riftbound/cards.py:18`, `riftbound/expansions.py:18` | | |

None overrides a method, a path, a language list, an `include` or any
parsing. **Nothing game-specific blocks their removal.** The one thing the
doc misses is in §2.

### Underscored members read across classes

Every member the doc lists is read across a class boundary, confirmed:

- `client._config` — `core/namespace.py:169,246`; `core/resource.py:70`
- `client._storage` — `core/namespace.py:168,248`; `core/resource.py:50`
- `client._http` — `core/namespace.py:185,195`; `core/cards.py:437,442`; `core/expansions.py:262,267`; `core/products.py:345`; `core/resource.py:101`; `account/namespace.py:67,70`
- `namespace._url` — `core/resource.py:54`; `core/cards.py:127`; `core/products.py:231`; `pokemon/listings.py:64`
- `namespace._request` — `core/cards.py:227`; `core/expansions.py:124`; `core/products.py:113`; `core/collection.py:118`; `pokemon/listings.py:235`
- `namespace._language_path` — `core/cards.py:642`; `core/expansions.py:390`

### Path names

Every segment in the After table matches `TCG` (`lib/tcgs.py:21-26`) and the
path blocks in `docs/api-endpoints.md`:

| Game | `TCG` value | Documented path |
|---|---|---|
| Pokémon | `pokemon` | `/pokemon/v1/...` (`:49`) |
| Lorcana | `lorcana` | `/lorcana/v1/...` (`:110`) |
| **One Piece** | `onepiece` | `/onepiece/v1/...` (`:164`) |
| Gundam | `gundam` | `/gundam/v1/...` (`:141`) |
| **Riftbound** | `riftbound` | `/riftbound/v1/...` (`:183`) |
| MTG | `magicthegathering` | `/magicthegathering/v1/...` (`:125`) |

The doc's two *(verify against the API)* marks are already answered. The
`sealed/` path for `ProductsResource` is also correct
(`core/products.py:55`).

### Design claims that hold

- **Folding `CardNamespace` in loses nothing.** Every one of the six games
  declares `cards_resource` and `expansions_resource`. No game has cards
  without expansions or the reverse.
- **`Never` type-checks.** mypy accepts `Never` against a bounded type
  parameter, and `await mtg.get_listing("x")` reveals `Never` at the call
  site (probe run against `python_version = "3.12"`, this project's config).
- **Client and namespace names do not overlap.** Measured: the intersection
  of `BaseClient`'s names with `BaseNamespace`, `CardNamespace`,
  `ProductNamespace` and `PokemonNamespace` is empty in all four cases.
  There is no `__init__` ordering problem either — see §2.

---

## 2. Contradicted

### `PokemonClient` does not forward twice

> *Before → Call chains:* `PokemonClient.get_card() → PokemonNamespace.get_card()` *"forwarded twice"*
> *Before → Problems:* *"Every method and its docstring would have to be written on both the client and the namespace."*

`pokemon/client.py` is 34 lines, all docstring. The class is:

```python
class PokemonClient(TCGClient, PokemonNamespace):   # pokemon/client.py:13
```

`TCGClient` (`core/client.py:644-669`) is already `BaseClient, BaseNamespace`,
and already builds the two halves in order:

```python
def __init__(self, config: ScrydexConfig | None = None) -> None:
    BaseClient.__init__(self, config)            # core/client.py:668
    self._namespace_base.__init__(self, self)    # core/client.py:669
```

All six game clients are built this way (`<game>/client.py:13`), and
`tests/unit/core/test_tcg_clients.py:89-130` asserts both halves arrive.
**The After decision `PokemonClient(BaseClient, PokemonNamespace)` is the
shipped design, not a change.** What the doc proposes is strictly worse: it
writes the two-step `__init__` out on each of the six clients where
`TCGClient` writes it once, and drops `_namespace_base`, whose docstring
records why it cannot be inferred — *"reading the namespace off this class's
own MRO would pick `BaseClient`"*.

### Listings and sealed products are not homeless

> *Before → Problems:* *"There's no place for optional endpoints. Listings and sealed products have nowhere to go."*

**Sealed products** are fully built, in `core/`:

- `ProductEntity` (`lib/models/entity.py:45`)
- `ProductsResource[ProductT]` at `path = "sealed"` (`core/products.py:33,55`), with `get`, `fetch`, `get_all`, `fetch_all`, `get_by_expansion`, `fetch_by_expansion`, `search`, `sync`
- `ProductNamespace[ProductT]` (`core/namespace.py:845`) with `get_product`, `get_all_products`, `get_expansion_products`, `search_products`, `sync_products`, and a `sync_catalog` override
- `PokemonProduct`, `OnePieceProduct`, and the tables in `storage/schema/pokemon.sql:20` and `one_piece.sql:12`

**Listings** are built too (Pokemon only): `PokemonListingsResource`
(`pokemon/listings.py:45`), `PokemonListing` (a `ListingEntity`),
`ListingSnapshot`, `scrydex_pokemon_listings`
(`storage/schema/pokemon.sql:49`), and three namespace methods
(`pokemon/namespace.py:113-247`).

The real problem is placement, not absence — see Blocker B4 and *Related
issues → A resource's storage reads live in the game package*.

### The Before class tree omits three classes and a client base

`ProductNamespace` (`core/namespace.py:845`), `ProductsResource`
(`core/products.py:33`), `PokemonListingsResource` (`pokemon/listings.py:45`)
and `TCGClient` (`core/client.py:644`) are all absent from the diagram. So is
the fact that `PokemonNamespace` and `OnePieceNamespace` inherit **two**
namespace bases, with a documented MRO requirement
(`core/namespace.py:851-852`: *"Mixed in before `CardNamespace`, so that
`sync_catalog` here folds the products into the result"*).

### `BaseResource` does not hold what the After section says it holds

> *After → Resources:* `BaseResource` holds "fetching, page walks, `limit`, plan checks and credit-cap errors / storage reads and writes, `max_age`, and coverage rows / the verbs `get`, `get_all`, `search` and `sync` / its own table access".

`BaseResource` is 76 lines (`core/resource.py:33-108`) and holds `path`,
`_url`, `_require_storage` and `_only_local`. None of the other four bullets
is on it. They are written three times over in `core/cards.py`,
`core/expansions.py` and `core/products.py`, around the one piece they do
share — `sweep` (`core/collection.py:40`). This is not a decision the doc
gets wrong, but it is work the migration costs nothing for as written.

### The per-game resource subclasses set more than `model`

Each also declares `_namespace: <Game>Namespace` and
`_repository: <Game>Repository` (`pokemon/cards.py:30-31` and the thirteen
others). They are annotation-only, and they are what narrows
`BaseResource._repository: Any` (`core/resource.py:45`) so that
`self._repository.get_card(...)` types as `PokemonCard | None`. Removing the
subclasses removes that narrowing.

### `catalog-namespace.md` does not exist

The path is `.local/branches/catalog-namespace/notes.md`. More to the point,
that document argues *against* two of this doc's decisions — splitting the
shared repository, and grouping `expansions/{id}/cards` by URL rather than by
return type — and the migration item only supersedes its **rename**.

---

## 3. Blockers

Each has a `> **Review:**` note in `notes.md` at the decision it affects.

### B1 — The generic `Namespace` does not type-check as written

*(note under **Namespace class**)*

`ClassVar` cannot carry a type parameter, so
`card_model: ClassVar[type[CardEntity]]` makes
`CardsResource(self, self.card_model)` infer `CardsResource[CardEntity]`.
Run against this project's mypy config verbatim from the doc:

```
error: Incompatible return value type (got "CardEntity", expected "CardT")  [return-value]
error: Incompatible return value type (got "ListingEntity", expected "ListingT")  [return-value]
```

Adding `_cards: CardsResource[CardT]` as a class-level annotation only moves
the error to construction (`Argument 2 ... expected "type[CardT]"`).

**Fix (verified clean):** type the model `ClassVar`s as `type[Any]` and let
the instance annotations carry the parameter — which is the shape already in
use at `core/namespace.py:232,239`
(`ClassVar[type[ExpansionCardsResource[Any]]]` beside
`_cards: ExpansionCardsResource[CardT]`).

The `Never` half works. The `TYPE_CHECKING` search stubs are **not** removed
by this change: all fourteen stay (`pokemon/namespace.py:76-99` and five
others), because `**params: Unpack[CardParamsT]` is still illegal.

### B2 — `expansions/{id}/cards` cannot move into `ExpansionsResource`

*(note under **Expansion cards**)*

Two independent reasons.

**The path is a coverage scope, read by code that has nothing to do with
fetching an expansion.** `_expansion_url` (`core/cards.py:106-129`) has three
callers inside `CardsResource` beyond `get_by_expansion`:

| Caller | Line | What it does with it |
|---|---|---|
| `_can_serve_locally` | `core/cards.py:543` | `search_cards` **routing** — asks `coverage.is_complete(self._expansion_url(id), held)` once per expansion the query is confined to |
| `sync` | `core/cards.py:667` | the `expansion_id` sync scope |
| `get_by_expansion` / `fetch_by_expansion` | `:781`, `:850` | the reads being moved |

After the move, `CardsResource.search` must reach into `ExpansionsResource`
to learn its own coverage key — a new dependency in the direction this doc is
trying to remove.

**`sweep` has no page-handoff seam.** `core/collection.py:40-178` is one loop
that requests, writes, validates and finally writes the coverage row, and it
is given the model, the write callable, `nested=("expansion",)`,
`params={"include": ...}` and a `served` callback all at once
(`core/cards.py:281-295`). "Hands each page to `CardsResource`" means either
rewriting `sweep` around a page handler or having `ExpansionsResource` call
`CardsResource._sweep`, which is not owning the request.

Also: the scope strings are **live data**. Deployed databases hold coverage
rows keyed `/pokemon/v1/expansions/base1/cards`
(`storage/schema/coverage.sql`); any builder producing a different string
orphans them silently and re-buys the expansion at full credit cost.

**Suggested alternative:** lift `_expansion_url` to `BaseResource` — it is
`expansions/{id}/{self.path}` in both `core/cards.py:127` and
`core/products.py:231`, so one method deletes the copy and keeps every scope
string byte-identical. Fold `ExpansionCardsResource` down into
`CardsResource` (free: all six games already subclass it). Leave
`ExpansionsResource` owning `expansions/` and nothing nested.

### B3 — `ListingsResource[ListingT]` at `listings/` cannot be built

*(note under **Listings and sealed products**)*

The SDK refuses `listings/` on purpose, and both the code and the endpoint
docs say why:

> *"The `listings` collection and `listings/{id}` are not implemented. The collection is every listing of every card, unbounded and growing with every sale, so there is no `total_count` that makes walking it safe and no timestamp that makes storing the result honest."* — `docs/api-endpoints.md:74-81`

> *"a listing is never stored on its own. What is stored is a snapshot, the top N listings of one card under one sort order, bought in one go and replaced whole, which is the only shape that can carry an honest timestamp."* — `pokemon/listings.py:9-13`

Concretely:

- The path the SDK serves is `cards/{id}/listings` (`pokemon/listings.py:64`), not `listings/`.
- There is no `get_listing(listing_id)`. `listings/{id}` *"went with the per-listing table it was the only reader of"* (`docs/api-endpoints.md:81`).
- The rows are keyed `(card_id, sort)` (`storage/schema/pokemon.sql:49`), and the verbs are `get` / `discover` / `refresh`, not `get` / `search` / `sync` — `docs/resources.md:94` has a whole section titled *"Listings are not synced"*.
- The generic breaks: `ListingT` would be `PokemonListing`, but the only read returns `ListingSnapshot | None`, which is a `PokemonModel` and **not** a `ListingEntity`.

**Suggested alternative:** keep `listing_model` and the `Never` slot — they
cost nothing and declare "this game has listings" in one place — but let
`ListingsResource[ListingT]` own `cards/{id}/listings` with `get` /
`discover` / `refresh`, which is `pokemon/listings.py` lifted into `core/`
unchanged. Drop `get_listing` and `listings/`.

### B4 — `client.storage` is already taken

*(note is in the migration item itself)*

The migration says *"Make cross-class members public: `client.config`,
`client.storage`, `client.http`"*. `BaseClient.storage` already exists and is
the public `StorageManager` (`core/client.py:89-94`, assigned at `:114`) —
the documented public management surface for inspecting, pruning, rebuilding
and compacting. `client._storage` is the `ScrydexStorage` behind it. Renaming
`_storage` to `storage` collides with a shipped public attribute.
`config` and `http` are free.

Related, and not a hard blocker but a design conflict: because `TCGClient`
*is* a namespace, making `namespace.request` public puts `client.request(path,
params)` — raw metered HTTP — on the public surface of all six game clients.
The doc's own rule is *"a public `cards` would give EUs a second way in
besides the flat methods"*, and
`tests/unit/core/test_tcg_clients.py:201-203` already asserts no `fetch*`
name leaks onto a client for the same reason. *(inferred: the test does not
cover `request`/`url`, so this would pass today — the conflict is with the
stated rule, not with a failing assertion.)*

### B5 — The `MTGNamespace` example claims a resource MTG does not have

*(note under **Namespace class**)*

```python
class MTGNamespace(Namespace[MTGCard, MTGExpansion, Never, MTGProduct]):
    product_model = MTGProduct
```

`docs/api-endpoints.md:33` records **no** `sealed` for `magicthegathering`,
and there is no `MTGProduct` anywhere in `src/` or `tests/`. MTG is in fact
the game with the fewest endpoints — it has no card collection either.

**Suggested alternative:** `Namespace[MTGCard, MTGExpansion, Never, Never]`
with neither optional model set, and show `product_model` on One Piece, which
has `OnePieceProduct` and a documented `sealed`
(`docs/api-endpoints.md:169-171`). Riftbound is the open case: its API serves
`sealed/{id}` (`docs/api-endpoints.md:187`) and the availability table says
`sealed` yes, but there is no `RiftboundProduct` and no products resource —
so it either gains one under this design or stays `Never` deliberately.

### Not a blocker, but needed: `UnsupportedResourceError` does not exist

Nothing in `src/`, `tests/` or `docs/` defines or mentions it. It is new work
in `errors.py`, under `LibraryError` beside `UnsupportedLanguageError`
(`errors.py:353`).

### Not a blocker: the non-game `BaseNamespace` subclasses

The full subclass tree is `CardNamespace`, `ProductNamespace`, `TCGClient`,
and through those the six game namespaces and six game clients.
`AccountNamespace` is **not** a `BaseNamespace` — it is a plain class
(`account/namespace.py:31`), so it cannot pick up card methods.

- `ProductNamespace` is a `BaseNamespace` subclass that is not a game, but
  the After design deletes it (products fold into `Namespace`), so it is not
  a problem.
- **`TCGClient` is the one that survives.** `class TCGClient(BaseClient,
  BaseNamespace)` would become `TCGClient(BaseClient, Namespace)` and gain
  card methods against models it never declares. Harmless — nothing
  instantiates `TCGClient` directly — but it needs `Namespace[Any, Any, Any,
  Any]` or no parameters, which the doc does not mention. Recorded in the
  Clients Review note.

---

## 4. Doc edits made

All in `.local/branches/namespace-resources/notes.md`. No decision in
*After* was changed; where the code shows one won't work, the text stands and
a `> **Review:**` note sits under it.

**Before → Classes**
1. Added `ProductNamespace`, `TCGClient`, `ProductsResource`, `PokemonListingsResource` and the game repository subclasses to the class tree, with file:line.
2. Added a paragraph recording what `BaseResource` actually holds (four of the five After bullets are not on it).

**Before → example**
3. Added the two-base `PokemonNamespace` declaration, which the section omitted.

**Before → Call chains**
4. Removed the `# forwarded twice` annotation and recorded `TCGClient`, `pokemon/client.py:13` and the real MRO.

**Before → Problems**
5. Corrected the "subclasses that add nothing" bullet to name the `_namespace`/`_repository` narrowing annotations.
6. Replaced "no place for optional endpoints" with what actually exists for products and listings, and where.
7. Replaced "`PokemonClient` forwards twice" with what is actually left (`TCGClient` subclasses `BaseNamespace`).
8. Completed the underscored-member list: added `client._read_plan`, `namespace._client`, `resource._namespace`, `resource._storage`, and noted `client.plan`/`client.require` are already public and already read this way.

**After → Namespaces**
9. Dropped both *(verify against the API)* marks; added a line confirming all six segments against `lib/tcgs.py:21-26` and `docs/api-endpoints.md`, and noting the attribute is `api_version`, not `version`.

**After → Resources**
10. Resource table: pointed `listings/` at the new subsection; added `expansions/{id}/sealed` to the `ProductsResource` row.
11. Added the paragraph on what is and isn't on `BaseResource` today, listing the three per-resource differences the lift must keep.
12. **New `#### Repositories` subsection** — a per-method table of which tables every `EntityRepository` method reads and writes; the two cross-table expansion writes (`upsert_card`, `upsert_product`) and why they exist; the page transaction's non-re-entrancy; and `StorageManager._entities`'s dependency on one object that writes both tables.
13. **New `#### Listings and sealed products` subsection** — what exists today for each, for which games, with file:line, plus the B3 Review note.
14. **`> **Review:**` note under *Expansion cards*** — B2.
15. **After → Per-game resources:** added the narrowing-annotation paragraph.

**After → Namespace class**
16. **`> **Review:**` note** — B1, with the quoted mypy errors and the verified fix.
17. **`> **Review:**` note** — B5, on the MTG example.

**After → Missing resources**
18. Noted that `UnsupportedResourceError` is new work and where it belongs.

**After → Clients**
19. **`> **Review:**` note** — the shape is already shipped as `TCGClient`; the explicit per-game `__init__` copies it six times; `_namespace_base`'s reason still holds; `TCGClient` needs `Namespace[Any, ...]`.
20. Added the measured zero-overlap result (`BaseClient`'s 21 names listed) and the test that already covers it.
21. Added the seven-member `NamespaceHost` table with every call site, and the `AccountNamespace` question.

**Migration**
22. Replaced the flat list with seven ordered commit groups (see §6).

**New `## Related issues` section**
23. Five issues, each scoped to these layers (see §5 for which are here vs. separate).

---

## 5. Separate issues

Architecture problems that need a change of their own, not this doc. Each is
also listed under *Related issues* in `notes.md` with its scope stated,
because each is adjacent to a migration commit.

### S1 — Every client builds six namespaces eagerly

`clients/unified.py:44-49` and `clients/local.py:74-79` construct all six
namespaces in `__init__`, and each namespace's `__init__` builds a repository
and two or three resources. A caller touching only `client.pokemon` pays for
six repository constructions and ~18 objects.

`BaseClient.account` and `BaseClient.images` are both `cached_property` for
exactly this reason (`core/client.py:174,246` — *"a caller who never touches
images never creates the folder"*), so the pattern is already here and the
namespaces are the one place it is not used.

Note a coupling if this is ever done: `_namespace_map`
(`core/client.py:439-451`) finds namespaces by scanning `vars(self)`, and a
`cached_property` namespace is absent from `vars` until first use — so the
event dispatch path would silently stop finding unused namespaces.
*(inferred from how `cached_property` stores its value; not exercised by a
test.)*

**Why separate:** it changes the construction and the event-dispatch
discovery path, which this doc's scope does not touch. Worth doing adjacent
to Commit 4, which rewrites `Namespace.__init__` anyway.

### S2 — `StorageManager` cannot see product or listing tables

`_ENTITIES` (`storage/manager.py:48-58`) routes only `cards` and
`expansions`, with the reason stated in its own docstring: *"A products or
listings body is read by each game's own repository, which storage cannot
import, so it is neither pruned nor reindexed."* So `prune` leaves product
bodies behind and `rebuild` cannot replay them.

This one has a direct fix inside the doc's scope — extracting a shared
`ProductRepository[ProductT]` in `storage/repositories/` is Commit 6, and it
is the reason to do that commit — but the `_ENTITIES` routing, `prune`'s
predicate (`_held_keys`) and the rebuild loop are `storage/` changes with
their own test surface (`tests/unit/storage/test_manager.py`). Listed here
as the follow-on.

### S3 — `BaseClient` reaches two layers down into a repository

`BaseClient._mark_stale` (`core/client.py:415-430`) does
`getattr(namespace, "repository", None)` and then calls
`repository.mark_stale(expansion_ids, **includes)`. The client reaches past
the namespace and the resources into the `{p}_cards` table.

Both halves of that transaction are card-shaped (`includes_*` bits and the
coverage flags), so it belongs on the cards resource. It is also *forced* by
Commit 6: after the split there is no single `repository` attribute to
`getattr`. **Half in scope, half not** — the plumbing must change with the
split; moving the responsibility onto the resource is a separate call.

---

## 6. Migration order

Seven commits, ordered so each leaves `pytest tests/unit` green and `mypy` at
its one pre-existing error. The full text with per-item file references is in
`notes.md`; this is the shape and the reasoning.

| # | Commit | Must land together? | Why here |
|---|---|---|---|
| 1 | Renames and public members | yes (a rename is atomic) | Pure naming. No behaviour, no types. Does the `client.storage` collision (B4) first, before anything depends on the new names. |
| 2 | Lift the shared resource machinery onto `BaseResource`; `sweep` becomes a method; lift `expansion_url` | yes | Everything after this assumes one implementation of the verbs. Doing it before the generic means the generic lands on a base that already holds the behaviour. Also deletes three cross-class private reads (S2 adjacent). |
| 3 | Fold `ExpansionCardsResource` down into `CardsResource` | yes | Free — all six games already subclass it, so no game loses a method. Deletes a class and 14 base-class references without touching types or storage. Separate from Commit 2 so the diff is readable. |
| 4 | The generic namespace: fold in `CardNamespace` and `ProductNamespace`, four models, remove the 14 subclasses, add `UnsupportedResourceError`, `sync_catalog` | **yes — one type-level change** | The models, the generic and the subclass removal cannot be separated: removing `cards_resource` requires `card_model` to exist, and removing the subclasses requires the model to be passed. Splitting it leaves mypy red mid-way. |
| 5 | `NamespaceHost`; point `TCGClient` at `Namespace` | yes | Type-level only — no client gains or loses a method. Depends on Commit 1's public names being settled, and on Commit 4 existing. |
| 6 | The repository split, plus the shared `ProductRepository` | **separate, and last of the code commits** | The only commit touching stored data's read path. Needs the two cross-table writes, the page transaction and `StorageManager._entities` handled together. Forces S3's plumbing. |
| 7 | Docs, `graft/` regeneration, supersede `catalog-namespace` | separate | Nothing depends on it; keeps six code commits reviewable. |

**Items the original checklist was missing**, all now in the doc:

- Rename `BaseNamespace` → `Namespace`, and the `__all__` / `test_surface.py:155-171` fallout.
- The `client.storage` collision (B4).
- Lift `_expansion_url` and delete its copy in `core/products.py:215-231`.
- Delete `ProductNamespace`, including its `sync_catalog` `super()` trick and its `type: ignore[misc]` (`core/namespace.py:1077-1085`).
- Add `UnsupportedResourceError` to `errors.py`, the root `__all__` and `docs/errors.md`.
- The `SyncResult` question: it is a three-field `NamedTuple` (`lib/sync.py:11`) unpacked as `cards, expansions, products`; a fourth count is a breaking shape change, and listings have no sync to count.
- Extract the duplicated product repository half (67 identical lines in `pokemon/repository.py:203-373` and `one_piece/repository.py:38-207`).
- `graft/` card regeneration — 22 files mention the four names.
- Every test, doc and `__all__` touched, enumerated below.

### What references the four names

**`CardNamespace`** — `core/namespace.py:42-46,203`, `core/__init__.py:25`,
the six `<game>/namespace.py`, `tests/unit/pokemon/test_resources.py`,
`tests/unit/test_surface.py:163`, `docs/architecture.md:89,190`,
`docs/api-endpoints.md`, `docs/queries.md`, `docs/resources.md`, 8 `graft/`
cards.

**`ExpansionCardsResource`** — `core/cards.py:29,727`,
`core/namespace.py:38,232,239`, `core/__init__.py:28`, the six
`<game>/cards.py`, `tests/unit/core/test_cards.py`,
`docs/architecture.md:91`, `docs/resources.md`, 7 `graft/` cards.

**`EntityRepository`** — `storage/repositories/entities.py:158`,
`storage/repositories/__init__.py`, `storage/__init__.py:9`,
`storage/manager.py:29,573,592`, `core/namespace.py:34,229,238`, the six
`<game>/repository.py`, `tests/unit/storage/test_repositories.py`,
`test_coverage.py`, `test_schema.py`, `docs/cache.md`, `docs/testing.md`, 8
`graft/` cards.

**`ProductNamespace`** (absent from the doc's Before, so absent from its
checklist) — `core/namespace.py:45,845`, `core/__init__.py:26`,
`pokemon/namespace.py:11,33`, `one_piece/namespace.py`,
`tests/unit/pokemon/test_languages.py`, `docs/queries.md`, 3 `graft/` cards.

**The 14 per-game resource subclasses** — each `<game>/__init__.py.__all__`,
`<game>/namespace.py`, `tests/support/cases.py`,
`tests/integration/conftest.py`, `tests/integration/test_refresh.py`,
`tests/unit/core/test_cards.py`, `test_collection.py`, `test_expansions.py`,
`tests/unit/storage/test_repositories.py`, `docs/architecture.md:224`
(the naming table names `PokemonCardsResource` as the example),
`docs/models.md`, `docs/resources.md:166-229`.

Nothing in `integrity/` references any of them.

---

## Appendix: baseline and probes

- `pytest tests/unit` — 1958 passed in 144.67s.
- `mypy` — 1 error, `storage/migrations/runner.py:41`, pre-existing and unrelated.
- B1 was tested with a standalone probe transcribing the doc's `Namespace` and `MTGNamespace` verbatim, run at `--python-version 3.12` (this project's `[tool.mypy] python_version`). Three variants were run: as written (2 errors), with class-level instance annotations (2 errors, moved to construction), and with `ClassVar[type[Any]]` plus instance annotations (clean).
- The name-overlap and `BaseNamespace` subclass-tree results were produced by importing every `scrydex.*` module and walking `__subclasses__` / `__mro__`.
- The 67-line verbatim duplication between the two product repository halves was measured by a normalised `difflib` diff (docstrings and comments stripped): identical but for the model name and the table prefix.
