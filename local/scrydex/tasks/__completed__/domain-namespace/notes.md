# v5 - Domain Namespace

## Overview

The SDK calls each game a "Domain" (`PokemonDomain`, the `Domain` enum, the
`CardDomain` / `ProductDomain` bases). That clashes with API terminology,
where a domain is a host:

- `api.scrydex.com`: data
- `images.scrydex.com`: images

What the SDK calls a domain is a **namespace**: one section of the data host,
under its own URL path, holding a set of resources. `PokemonDomain` is the
`pokemon` namespace of `api.scrydex.com`.

**Scope: this is a rename only.** The classes keep their behavior,
resources, inheritance, and public methods. Only the names, and the wording
that describes them, change.

## Terminology

| Term          | Meaning                                                          | Example                                  |
|---------------|------------------------------------------------------------------|------------------------------------------|
| **Domain**    | A Scrydex host. Prose only; no SDK class or enum is named for it. | `api.scrydex.com`, `images.scrydex.com`  |
| **TCG**       | Which game.                                                      | `TCG.POKEMON`                            |
| **Namespace** | One section of the data host: a URL path, a version, resources.  | `PokemonNamespace`, `AccountNamespace`   |
| **Resource**  | One kind of data in a namespace, and how to retrieve it.         | `PokemonCardsResource`                   |

In docs and comments, write "game" in prose and `TCG` in code.

`Domain` also means two things in this codebase that are neither a host nor
a game, and neither is touched: see [Names that stay](#names-that-stay).

## Renames

### Enum: `Domain` -> `TCG`

`scrydex.lib.Domain` becomes `scrydex.lib.TCG`. It has two jobs, with the
same value for both:

- **User-facing:** how a user says which game they mean.
- **Internal:** which namespace a request goes to. `TCG.POKEMON` maps to
  `PokemonNamespace` and its URL path.

It is a `StrEnum` in `src/scrydex/lib/domains.py`, which becomes
`src/scrydex/lib/tcgs.py`. Six members, and every value is the API's own
path segment for that game (`docs/api-endpoints.md:29-36`):

| Member      | Value                | Package     |
|-------------|----------------------|-------------|
| `POKEMON`   | `pokemon`            | `pokemon`   |
| `LORCANA`   | `lorcana`            | `lorcana`   |
| `RIFTBOUND` | `riftbound`          | `riftbound` |
| `GUNDAM`    | `gundam`             | `gundam`    |
| `ONE_PIECE` | `onepiece`           | `one_piece` |
| `MTG`       | `magicthegathering`  | `mtg`       |

Two values differ from the member name, and that is deliberate: the value is
the API's segment and the name is the SDK's. The `package` property
(`name.lower()`) is the third name, and it is what the SQL table prefixes,
the schema filenames and the client attributes are all built from.
**`package` keeps its name and its values** — nothing about a package
directory changes.

### Classes

Every class whose name says "domain" and means a game:

| Before            | After                | Where                    |
|-------------------|----------------------|--------------------------|
| `BaseDomain`      | `BaseNamespace`      | `core/domain.py:52`      |
| `CardDomain`      | `CardNamespace`      | `core/domain.py:203`     |
| `ProductDomain`   | `ProductNamespace`   | `core/domain.py:845`     |
| `DomainClient`    | `TCGClient`          | `core/client.py:645`     |
| `PokemonDomain`   | `PokemonNamespace`   | `pokemon/domain.py:32`   |
| `LorcanaDomain`   | `LorcanaNamespace`   | `lorcana/domain.py:25`   |
| `MTGDomain`       | `MTGNamespace`       | `mtg/domain.py:25`       |
| `GundamDomain`    | `GundamNamespace`    | `gundam/domain.py:25`    |
| `OnePieceDomain`  | `OnePieceNamespace`  | `one_piece/domain.py:27` |
| `RiftboundDomain` | `RiftboundNamespace` | `riftbound/domain.py:25` |

`DomainClient` becomes **`TCGClient`**, not `NamespaceClient`. It is a client
restricted to one TCG, and the name says only which game. `NamespaceClient`
would read as "a namespace that is a client", which the account-usage notes
rule out ("Namespaces are not Clients"); `TCGClient` leaves that rule intact
while `PokemonClient` goes on inheriting `PokemonNamespace`.

Their bases today, which this change does not alter:

| Class             | Bases                                                                        |
|-------------------|------------------------------------------------------------------------------|
| `BaseDomain`      | `object`                                                                       |
| `CardDomain`      | `BaseDomain`, generic over `[CardT: CardEntity, ExpansionT: ExpansionEntity]`   |
| `ProductDomain`   | `BaseDomain`, generic over `[ProductT: ProductEntity]`                         |
| `DomainClient`    | `BaseClient`, `BaseDomain`                                                     |
| `PokemonDomain`   | `ProductDomain[PokemonProduct]`, `CardDomain[PokemonCard, PokemonExpansion]`   |
| `OnePieceDomain`  | `ProductDomain[OnePieceProduct]`, `CardDomain[OnePieceCard, OnePieceExpansion]` |
| `LorcanaDomain`   | `CardDomain[LorcanaCard, LorcanaExpansion]`                                    |
| `MTGDomain`       | `CardDomain[MTGCard, MTGExpansion]`                                            |
| `GundamDomain`    | `CardDomain[GundamCard, GundamExpansion]`                                      |
| `RiftboundDomain` | `CardDomain[RiftboundCard, RiftboundExpansion]`                                |

`ProductDomain` is mixed in **before** `CardDomain` on the two games that
have both, so that `ProductDomain.sync_catalog` folds products into the
result `CardDomain.sync_catalog` returns (`core/domain.py:850-852`,
`core/domain.py:1054`). The MRO is load-bearing; the rename keeps the base
order exactly.

There is a second family of classes whose name says "domain" and means a
game, on the model axis rather than the namespace axis:

| Before           | After          | Where                     |
|------------------|----------------|---------------------------|
| `DomainModel`    | `TCGModel`     | `lib/models/domain.py:16` |
| `is_domain_base` | `is_tcg_base`  | `lib/models/domain.py:28` |

These are not namespaces. `TCGModel` is the base a model's *game* base
(`PokemonModel`, `LorcanaModel`) is a direct child of, and `is_tcg_base`
tests for exactly that — a direct child, which is what refuses the base
itself, every kind base, and every concrete model.

Seven public generic signatures carry the bound, and all seven rename to
`[D: TCGModel]`:

| Signature | Where |
|---|---|
| `CardImage[D: DomainModel]` | `models/card_image.py:14` |
| `CardMarketplace[D: DomainModel]` | `models/card_marketplace.py:14` |
| `CardPrice[D: DomainModel]` | `models/card_price.py:22` |
| `CardVariant[D: DomainModel, V: ScrydexEnum]` | `models/card_variant.py:18` |
| `GradeCount[D: DomainModel]` | `models/pop_report.py:13` |
| `PopulationReport[D: DomainModel]` | `models/pop_report.py:28` |
| `PriceTrend[D: DomainModel]` | `models/price_trend.py:11` |

With them: the `SharedModel.__class_getitem__` guard and its message
(`lib/models/shared.py:97-100`), which names "a domain base such as
PokemonModel" in a `TypeError` a user sees; the `is_domain_base` import at
`lib/models/shared.py:19`; and the `DOMAIN_BASES` tuple and
`test_is_domain_base_*` names in `tests/unit/models/test_model_hierarchy.py`.
The SDK is unreleased, so `scrydex.DomainModel` and
`scrydex.lib.is_domain_base` get no aliases.

### Modules

| Before                         | After                            |
|--------------------------------|----------------------------------|
| `scrydex/core/domain.py`       | `scrydex/core/namespace.py`      |
| `scrydex/pokemon/domain.py`    | `scrydex/pokemon/namespace.py`   |
| `scrydex/lorcana/domain.py`    | `scrydex/lorcana/namespace.py`   |
| `scrydex/mtg/domain.py`        | `scrydex/mtg/namespace.py`       |
| `scrydex/gundam/domain.py`     | `scrydex/gundam/namespace.py`    |
| `scrydex/one_piece/domain.py`  | `scrydex/one_piece/namespace.py` |
| `scrydex/riftbound/domain.py`  | `scrydex/riftbound/namespace.py` |
| `scrydex/lib/domains.py`       | `scrydex/lib/tcgs.py`            |
| `scrydex/lib/models/domain.py` | `scrydex/lib/models/tcg.py`      |

`scrydex/riftbound/enums/domain.py` **stays**: it is the Riftbound colour
identity, not a game.

Every game has a `domain.py`, each re-exported with `from .domain import *`
at line 25 of its package `__init__.py`, and the `TYPE_CHECKING` imports in
each game's resource modules point at it:

```text
<game>/cards.py:9        from .domain import <Game>Domain
<game>/expansions.py:9   from .domain import <Game>Domain
<game>/client.py:5       from .domain import <Game>Domain
pokemon/listings.py:30   from .domain import PokemonDomain
pokemon/products.py:9    from .domain import PokemonDomain
one_piece/products.py:9  from .domain import OnePieceDomain
```

`AccountNamespace` already lives in `scrydex/account/namespace.py`, so every
area ends up with its namespace in a `namespace.py`.

### Class attribute: `domain` -> `tcg`

```python
# before
domain: ClassVar[Domain] = Domain.POKEMON

# after
tcg:    ClassVar[TCG]    = TCG.POKEMON
```

Declared on `BaseDomain` (`core/domain.py:60`) and set by all six games
(`pokemon/domain.py:54`, `lorcana/domain.py:38`, `mtg/domain.py:38`,
`gundam/domain.py:38`, `one_piece/domain.py:44`, `riftbound/domain.py:38`).

Everything that reads `.domain` on a namespace reads `.tcg` instead:

| Reader                       | What it does                                            |
|------------------------------|---------------------------------------------------------|
| `core/domain.py:84`          | `_url` builds `/{self.domain.value}/{self.api_version}`  |
| `core/domain.py:121`         | `UnsupportedLanguageError(self.domain.value, ...)`       |
| `core/client.py:122`         | `getattr(type(self), "domain", None)` — a string literal |
| `core/client.py:448`         | `found[self.domain] = self` in `_domain_map`             |
| `core/client.py:451`         | `found[value.domain] = value` in `_domain_map`           |
| `tests/support/cases.py:144` | `f"/{case.domain.domain.value}/v1"`                      |

`core/client.py:122` is the one a find-and-replace misses: the attribute is
named as the string `"domain"`, because `BaseClient.__init__` runs before
the namespace half of a `DomainClient` exists. It has to change in the same
commit as the attribute.

### Wording

Docstrings and comments that call a game or namespace a "domain" change
with the names. For example, in `PokemonNamespace`
(`pokemon/domain.py:35-50`):

- "Listings are served for this domain alone" -> "for this namespace alone"
- "typed against one list for all six domains" -> "for all six TCGs"
- "`CardDomain`'s and ... `ProductDomain`'s" -> "`CardNamespace`'s and ...
  `ProductNamespace`'s"

### Other uses of "domain" meaning a game

These are the same concept under the old name, so they rename too:

- [ ] **The event filter.** Not the webhook config, which has no `domain`
      at all — `config/webhook.py` is clean. `domain=` -> `tcg=` on
      `BaseClient.event` (`core/client.py:273`), `EventDispatcher.add`
      (`events/dispatch.py:130`) and `EventDispatcher.on`
      (`events/dispatch.py:224`); the `_Handler.domain` field
      (`events/dispatch.py:57`) and its `match`
      (`events/dispatch.py:80`); `EventDispatcher.__init__(domain=)` and
      its `self._domain` (`events/dispatch.py:115-116`); `Event.domain`
      (`events/models.py:67`); the `Domain(slug)` parse
      (`events/models.py:259`); and the error string `"domain= is not
      accepted here"` (`events/dispatch.py:164`).
- [ ] `NotFoundError.domain` -> `NotFoundError.tcg` (`errors.py:138-139`),
      and `UnsupportedLanguageError.domain` -> `.tcg`
      (`errors.py:376-379`). **Both stay typed `str`** in this branch —
      see [The coverage column and the error fields](#the-coverage-column-and-the-error-fields).
- [ ] The `scrydex_coverage` table's `domain` column -> `tcg`, as a
      **`v007` migration** paired with the schema edit. Details in the
      next section.
- [ ] The public `Coverage` dataclass's `domain` field
      (`storage/manager.py:272`), which `client.storage.coverage()`
      returns, and the `ORDER BY domain, resource, expansion_id` and
      `row["domain"]` reads around it (`storage/manager.py:346-354`).
- [ ] `StorageManager.reindex(domain=)` (`storage/manager.py:450`) and
      `StorageManager.clear(domain=)` (`storage/manager.py:500`) — public
      keyword arguments, used in `README.md:266`.
- [ ] `_table(domain, resource)` (`storage/manager.py:63`) and
      `_entity_tables(domain=)` (`storage/manager.py:599`).
- [ ] `ResponsesRepository.stored(domain=)`
      (`storage/repositories/responses.py:129`) and `delete_domain()`
      (`storage/repositories/responses.py:199`).
- [ ] `CoverageRepository`'s `domain, resource, expansion_id` unpacking of
      `path_parts` and the SQL around it
      (`storage/repositories/coverage.py:111-272`).
- [ ] `path_parts()` returning "the domain, the last resource segment and
      the last ID segment" (`api/utils.py:85-99`).
- [ ] `BaseResource._domain` and `BaseResource.__init__(self, domain:
      BaseDomain)` (`core/resource.py:43-50`), plus every
      `self._domain._request(...)` call site (`core/cards.py:227`,
      `core/expansions.py:124`, `core/products.py:113`,
      `core/collection.py:118`, `pokemon/listings.py:235`).
- [ ] `BaseClient._domain_map()` (`core/client.py:440`) and the
      `dict[Domain, BaseDomain]` it is typed with.
- [ ] `DomainClient._domain_base` (`core/client.py:658`) ->
      `TCGClient._namespace_base`, and the six `_domain_base =
      <Game>Domain` assignments in `<game>/client.py`. The attribute is
      named for *what it holds* — `type[BaseNamespace]`, the namespace
      half built second — not for the class it sits on, so
      `_namespace_base` rather than `_tcg_base`. It is private and
      reversible; change it if you read it the other way.
- [ ] The import convention. There is no "domains are isolated" string to
      change: the rule is written as **"no package a domain imports may
      import a domain"** (`docs/architecture.md:34-35`), and the
      `import-organizing` skill states it generically, as `<isolated>`
      packages. The architecture wording becomes "no package a game
      namespace imports may import a game namespace". The test that holds
      it, `test_the_shared_layer_imports_no_domain_and_no_client`
      (`tests/unit/test_surface.py:225`), renames with it, and so does the
      `clients/__init__.py` ordering note at `docs/architecture.md:45`.
- [ ] Docs and log messages: `docs/architecture.md` (42 hits),
      `docs/models.md` (62), `docs/resources.md` (30), `docs/clients.md`
      (29), `docs/cache.md` (23), `docs/testing.md` (17),
      `docs/api-endpoints.md` (16), `docs/queries.md` (12),
      `docs/errors.md` (10), plus `README.md`, `tests/README.md`,
      `pyproject.toml:123`, `.github/ISSUE_TEMPLATE/feature_request.md`
      and `.claude/CLAUDE.md`. `storage/manager.py:537` logs `"every
      domain"`; `core/client.py:419` logs `"%s is not served by this
      client"` with an `Event.domain`.
- [ ] Examples: `examples/05_domain_clients.py` (its filename included),
      `06_syncing_data.py`, `10_type_library.py`, `11_base_models.py`
      (its `describe_domain` helper), `14_webhook_events.py` (which uses
      `Domain.POKEMON` and `domain=` eleven times).
- [ ] `integrity/checks/cards.py` and `integrity/checks/expansions.py`,
      which call their local variables `domains` and `domain_client`.
- [ ] The `{domain}` placeholder in the image URL docstrings
      (`images.py:46`, `:187`, `:297`, `:328`). In an image URL the first
      path segment is the *game* slug, so it reads `{tcg}` after this
      change — even though the host there really is a domain.

### The coverage column and the error fields

**The column renames through a `v007` migration, paired with the schema
edit.** Neither half works alone: `schema/coverage.sql` is what creates the
table on a *new* database, and the migration is what renames it on an
*existing* one. Editing only the schema would leave every pre-release
database with a `domain` column the code no longer reads.

`ScrydexStorage._init_schema` runs `upgrade(conn)` **before**
`_load_schema(conn)` (`storage/storage.py:189`), which makes the pairing
safe in both directions:

| Opening | What happens |
|---|---|
| A new file | `v007` finds no `scrydex_coverage`, does nothing; `coverage.sql` then creates it with `tcg`. |
| A `v006` file | `v007` finds the table with `domain` and renames it; `CREATE TABLE IF NOT EXISTS` is then a no-op. |

The step follows `v006_add_metadata_schema_version.py` exactly — the
`columns()` guard makes it idempotent, and the empty frozenset that
`columns()` returns for a missing table is what covers the new-file case:

```python
# storage/migrations/steps/v007_rename_coverage_domain_to_tcg.py
async def apply(conn: aiosqlite.Connection) -> None:
    if "domain" in await columns(conn, "scrydex_coverage"):
        await conn.execute(
            "ALTER TABLE scrydex_coverage RENAME COLUMN domain TO tcg"
        )

MIGRATION = Migration(7, "rename the coverage domain column to tcg", apply)
```

`RENAME COLUMN` carries the `PRIMARY KEY (domain, resource, expansion_id)`
over with it (`storage/schema/coverage.sql:10`), so the key needs no separate
step. Register it in `migrations/registry.py` — the import block and the
`MIGRATIONS` tuple — which moves `SCHEMA_VERSION` to `7`; the registry's own
contiguity check (`registry.py:38-46`) and
`test_every_step_module_is_registered_under_its_number`
(`tests/unit/storage/test_migrations.py:49`) both enforce that.

The migration test upgrades a `v006` database **with rows in it**, modelled
on `test_the_includes_columns_are_added_and_existing_rows_read_zero`
(`tests/unit/storage/test_migrations.py:93-121`): create
`scrydex_coverage` under the old column names, insert a row, `await
upgrade(conn)`, then assert `tcg` is a column, `domain` is not, and the row's
value survived the rename.

The baseline squash folds `v001`–`v007` later, so this is not work the
baseline makes redundant — it is what keeps pre-release files readable until
the baseline lands.

**The error fields stay `str`.** `TCG` is a `StrEnum` whose values are the
path segments, so retyping `NotFoundError.tcg` to `TCG | None` looked
available — but a path segment reaches it that has **no matching member**.
`api/http.py:232` raises `NotFoundError(*path_parts(path))` for a 404 on
*any* path, and `AccountNamespace.get_usage` sends `/account/v1/usage`
through that same `ScrydexHTTP.get` (`account/namespace.py:70`), so
`path_parts` yields `"account"` and `TCG("account")` is a `ValueError`. The
same holds for `UnsupportedLanguageError`. Both fields are renamed and left
`str`; the retype is an Open Question.

### Names that stay

Three groups keep "domain", because it does not mean a game:

| Name | Where | Why |
|---|---|---|
| `Domain` (Riftbound) | `riftbound/enums/domain.py:12`, exported as `scrydex.riftbound.Domain` and `scrydex.riftbound.enums.Domain` | A Riftbound card's colour identity. With it, the `domain` and `domains` fields on `RiftboundCard` (`riftbound/models/card.py:45-46`) and `RiftboundCardParams` (`riftbound/params.py:46-47`), which are the API's own field names. |
| `Keyword.DOMAIN = "Domain"` | `mtg/enums/keyword.py:438` | A Magic: The Gathering keyword ability, as the API names it. |
| `IMAGE_HOST` and the `api.scrydex.com` prose | `images.py:39`, `api/http.py` | The actual hosts — the sense this rename is making room for. |

Renaming the game enum to `TCG` removes a real collision: today
`scrydex.lib.Domain` and `scrydex.riftbound.Domain` are two different enums
with the same name, and `vision/models/analysis.py:33` already works around
it by calling its field `game: Domain`.

### Public names that change

The SDK is unreleased, so none of these get a compatibility alias. They are
what a user would see move:

- `scrydex.Domain` (`__init__.py:130`) -> `scrydex.TCG`
- `scrydex.DomainModel` (`__init__.py:144`) -> `scrydex.TCGModel`
- `scrydex.lib.Domain` -> `.TCG`, `scrydex.lib.DomainModel` -> `.TCGModel`,
  `scrydex.lib.is_domain_base` -> `.is_tcg_base` (`lib/__init__.py:20,32,33`)
- The seven `[D: DomainModel]` generic signatures in `scrydex.models`
- The `TypeError` message a bad subscription raises
  (`lib/models/shared.py:99-100`)
- `scrydex.Coverage.domain` -> `.tcg`
- `client.storage.clear(domain=...)` and `client.storage.reindex(domain=...)`
- `client.event(..., domain=...)` and `Event.domain`
- `NotFoundError.domain` and `UnsupportedLanguageError.domain`
- The six `<Game>Domain` classes, each exported from its own package
  (`<game>/__init__.py`), though **not** from the root

`scrydex.core` is not public (`docs/architecture.md:188`), and
`tests/unit/test_surface.py:152-166` asserts that `BaseDomain`,
`CardDomain`, `BaseResource`, `BaseClient` and `DomainClient` are *absent*
from the root. That list renames with the classes.

### Dynamic and string-built names

A find-and-replace misses these:

| Site | What it is |
|---|---|
| `core/client.py:122` | `getattr(type(self), "domain", None)` — the ClassVar named as a string |
| `core/client.py:417` | `getattr(domain, "repository", None)` — reads a namespace by attribute name |
| `events/models.py:259` | `Domain(slug)` — builds the enum from a webhook payload string |
| `storage/manager.py:86` | `f"scrydex_{Domain(domain).package}_{entity}"` — table names from `package` |
| `storage/storage.py:201-210` | schema rendered per `Domain`, reading `schema_dir / f"{domain.package}.sql"` |
| `storage/migrations/steps/v001...py:36`, `v004...py:42` | `for domain in Domain:` building `f"scrydex_{domain.package}_cards"` |
| `lib/models/shared.py:91-108` | the `__class_getitem__` guard and its registry, keyed on a game base |
| `tests/unit/clients/test_unified.py:108-227` | `getattr(unified, domain.package)` |
| `tests/unit/test_surface.py:151` | `import_module(f"scrydex.{domain}.enums")` |
| `tests/unit/pokemon/test_resources.py:150` | `getattr(domain, attr)` over `_cards`, `_expansions`, `_listings`, `_products` |

All of them go through `TCG.package` or a package name, and **`package` and
the package directories do not change**, so only the enum's own name and the
local variable names move. The one real trap is `core/client.py:122`.

## Anatomy of a URL

Each segment of a data URL belongs to one layer:

```text
api.scrydex.com / pokemon / v1 / cards / base1-4
└── domain ───┘   └ namespace ┘   └─ resource ─┘
                  path + version   collection + item
```

| Segment           | What it is                  | Owned by                                 |
|-------------------|-----------------------------|------------------------------------------|
| `api.scrydex.com` | Domain (host)               | Client (the HTTP session)                |
| `pokemon`         | Namespace path              | `PokemonNamespace`                       |
| `v1`              | Namespace version           | `PokemonNamespace`                       |
| `cards`           | Resource (a collection)     | `PokemonCardsResource`                   |
| `base1-4`         | One record in the resource  | A model (`PokemonCard`), found by its id |

The test for which is which:

- **A namespace contains resources.** `pokemon` holds cards, expansions,
  products, and listings. It is a prefix that groups them, and nothing is
  fetched from it directly.
- **A resource contains records.** `cards` holds cards, and it is what gets
  fetched, searched, and synced. An id such as `base1-4` is a record of
  the resource, not another layer.
- **Anything nested under a record is a sub-resource**, still a resource.
  Only the prefix before the version is ever a namespace.

Pokemon inserts a language segment between the version and the resource
(`/pokemon/v1/en/cards`), and that segment is the namespace's too:
`BaseDomain._url` splices it in and `BaseDomain._language_path` resolves it
(`core/domain.py:83-124`).

## Ownership

Each layer answers one question.

```text
Client               which namespaces can be used?
 |-- Namespace       which path and version, and which resources?
      |-- Resource   how is this data retrieved?
```

### `Client`: what namespaces can be used

- `Scrydex` constructs all six game namespaces as plain attributes named
  `TCG.package` — `pokemon`, `lorcana`, `riftbound`, `gundam`, `one_piece`,
  `mtg` (`clients/unified.py:42-47`). `LocalScrydex` constructs the same six
  under the same names (`clients/local.py:74-79`).
- A game-restricted client **is** its namespace rather than holding one.
  `PokemonClient(DomainClient, PokemonDomain)` inherits both halves, so the
  calls are `client.get_card(...)`, not `client.pokemon.get_card(...)`
  (`pokemon/client.py:13`, `core/client.py:645`). That is `DomainClient`'s
  doing, and it is why `BaseClient` has to read `"domain"` by `getattr`.
- `client.account` exists today as a `cached_property` on `BaseClient`
  (`core/client.py:174-183`), so it is on all eight clients — `Scrydex`,
  `LocalScrydex` and the six game clients alike.
- It owns what the namespaces share: config, the HTTP session, the plan,
  storage, `run()`, and webhook dispatch.

### `Namespace`: what version, what resources, what path

- **The literal URL path** of the namespace on the data host. It is not
  stored separately: `BaseDomain._url` composes it from the enum, as
  `f"/{self.domain.value}/{self.api_version}"` (`core/domain.py:84`). After
  the rename that reads `self.tcg.value`.
- **The API version** it targets: `api_version: ClassVar[str] = "v1"` on
  `BaseDomain` (`core/domain.py:63`). It is hard-coded there, no game
  overrides it, and nothing derives it from the enum. A second, unrelated
  `API_VERSION = "v1"` lives in `storage/storage.py:33`, where it stamps
  stored responses and invalidates them on an API bump; the two constants
  are not wired together.
- **Which resources are available:** `cards_resource` and
  `expansions_resource` on `CardDomain` (`core/domain.py:232,235`),
  `products_resource` on `ProductDomain` (`core/domain.py:865`),
  `repository_cls` on `CardDomain` (`core/domain.py:229`), plus any
  resource the game alone has — Pokemon's listings, built directly in
  `PokemonDomain.__init__` with no slot at all (`pokemon/domain.py:101-103`).
- For game namespaces: its `tcg`, plus game-specific facts such as
  `languages` (`core/domain.py:66`, overridden only by Pokemon at
  `pokemon/domain.py:65`).

A namespace's **public methods** make no requests: each hands off to a
resource, as `PokemonDomain.get_listings` hands off to
`self._listings.get(...)` and `ProductDomain.get_product` to
`self._products.get(...)` (`core/domain.py:894`). But the **transport funnel
lives on the namespace, not on the resource**. `BaseDomain._request` is the
one method that reaches the metered API, and every resource calls back up
into it as `self._domain._request(...)` (`core/cards.py:227`,
`core/expansions.py:124`, `core/products.py:113`, `core/collection.py:118`,
`pokemon/listings.py:235`). Stored-response replay, the storage write and
the plan check all happen there (`core/domain.py:126-201`,
`docs/architecture.md:54`).

### `Resource`: how to retrieve

- Endpoints, request and query building, and parsing responses into models.
- Pagination, sync, and refresh behavior.
- Whether data comes from the API or local storage.

A resource never decides its own path or version. It declares one segment,
`path: ClassVar[str]` (`core/resource.py:41`), and `BaseResource._url`
prefixes it with its namespace's (`core/resource.py:53-54`).

## Two Hierarchies

Namespaces and resources each have their own class hierarchy, with their
own abstract bases. The suffix says which side a class is on: every
`*Namespace` is a namespace, and every `*Resource` is a resource.

```text
Namespaces (what the user calls)       Resources (how data is fetched)

BaseNamespace                          BaseResource
 |-- CardNamespace                      |-- CardsResource              (abstract)
 |    |-- PokemonNamespace              |    |-- ExpansionCardsResource (abstract)
 |    |-- OnePieceNamespace             |         |-- PokemonCardsResource
 |    |-- LorcanaNamespace              |         |-- LorcanaCardsResource
 |    |-- MTGNamespace                  |         |-- MTGCardsResource
 |    |-- GundamNamespace               |         |-- GundamCardsResource
 |    |-- RiftboundNamespace            |         |-- OnePieceCardsResource
 |-- ProductNamespace                   |         |-- RiftboundCardsResource
 |    |-- PokemonNamespace              |-- ExpansionsResource         (abstract)
 |    |-- OnePieceNamespace             |    |-- PokemonExpansionsResource
 |-- TCGClient                          |    |-- (five more, one per game)
      |-- PokemonClient                 |-- ProductsResource           (abstract)
      |-- (five more, one per game)     |    |-- PokemonProductsResource
                                        |    |-- OnePieceProductsResource
                                        |-- PokemonListingsResource
```

Three things to read off it:

- **`PokemonNamespace` and `OnePieceNamespace` appear under both namespace
  bases**, because they inherit both, product base first.
- **`TCGClient` is on the namespace side too.** It is
  `BaseClient` + `BaseNamespace`, and the six game clients hang off it.
- **`PokemonListingsResource` hangs straight off `BaseResource`**
  (`pokemon/listings.py:45`), with no abstract middle: it is the one
  resource only a single game has.

### Namespace bases

`CardNamespace` and `ProductNamespace` are kinds of namespace: "a namespace
that serves cards (and expansions)" and "a namespace that serves products".

- They give a namespace its user-facing methods and its resource slots.
- They exist because games differ: all six have cards, and only Pokemon and
  One Piece have products (`one_piece/domain.py:32-35`).
- Their methods hand each call to the resource in the matching slot.

| Base            | Slots it declares                                         | Methods it provides |
|-----------------|-----------------------------------------------------------|---------------------|
| `BaseDomain`    | `domain`, `api_version`, `languages`, `repository`          | `_url`, `_language_path`, `_request` |
| `CardDomain`    | `repository_cls`, `cards_resource`, `expansions_resource`   | `get_card`, `get_all_cards`, `search_cards`, `get_expansion_cards`, `get_expansion`, `get_all_expansions`, `search_expansions`, `sync_cards`, `sync_expansions`, `sync_catalog` |
| `ProductDomain` | `products_resource`                                         | `get_product`, `get_all_products`, `get_expansion_products`, `search_products`, `sync_products`, `sync_catalog` |
| `PokemonDomain` | none — builds `_listings` in `__init__`                     | `get_listings`, `discover_listings`, `refresh_listings` |

A slot is a `ClassVar[type[...]]`. `__init__` instantiates it onto a private
attribute — `self._cards` and `self._expansions`
(`core/domain.py:249-250`), `self._products` (`core/domain.py:872`),
`self._listings` (`pokemon/domain.py:103`) — and every public method reads
that attribute. `sync_catalog` is defined on **both** bases and co-operates
through the MRO, which is why the base order matters.

The six games also restate `search_cards`, `search_expansions` and
`search_products` under `TYPE_CHECKING` as annotation-only stubs, so each
one's `**params` is typed against its own `TypedDict`
(`pokemon/domain.py:74-98`). Those stubs carry
`# type: ignore[override]` and move with the classes.

### Resource bases

The abstract resources are already named for the resource, plural to match
the URL segment and the concrete classes. **They do not rename.**

| Abstract                 | Where                   | Concrete (per game)                                   | URL segment  |
|--------------------------|-------------------------|-------------------------------------------------------|--------------|
| `BaseResource`           | `core/resource.py:33`   | —                                                      | —            |
| `CardsResource`          | `core/cards.py:63`      | —                                                      | `cards`      |
| `ExpansionCardsResource` | `core/cards.py:727`     | `PokemonCardsResource` and five more                   | `cards`      |
| `ExpansionsResource`     | `core/expansions.py:43` | `PokemonExpansionsResource` and five more              | `expansions` |
| `ProductsResource`       | `core/products.py:33`   | `PokemonProductsResource`, `OnePieceProductsResource`  | `sealed`     |
| —                        | —                       | `PokemonListingsResource`                              | `listings`   |

`ExpansionCardsResource` is the layer the first sketch of this missed:
`CardsResource` holds the card calls, and the subclass adds
`get_by_expansion` and `fetch_by_expansion` for the six games that serve
`expansions/{id}/cards` (`docs/resources.md:189-190`). The `cards_resource`
slot is typed against the subclass, not the base (`core/domain.py:232`).

The product URL segment is `sealed`, not `products`
(`tests/unit/pokemon/test_resources.py:146`).

### How they connect

A namespace base declares a slot, and a concrete resource fills it:

```python
class PokemonNamespace(
    ProductNamespace[PokemonProduct],
    CardNamespace[PokemonCard, PokemonExpansion],
):
    tcg:                 ClassVar[TCG] = TCG.POKEMON
    repository_cls      = PokemonRepository
    cards_resource      = PokemonCardsResource       # fills CardNamespace's slot
    expansions_resource = PokemonExpansionsResource
    products_resource   = PokemonProductsResource    # fills ProductNamespace's slot
```

| Class           | Side      | Job                                                          |
|-----------------|-----------|--------------------------------------------------------------|
| `CardNamespace` | Namespace | Gives a namespace card methods and the `cards_resource` slot |
| `CardsResource` | Resource  | Defines how cards are fetched for that slot                  |

### Why they stay separate

A namespace is not a resource with extra methods. Combining them fails for
three reasons:

- **A namespace spans several resources.** `CardNamespace` alone covers
  cards and expansions, and `PokemonNamespace` adds products and listings.
  One class cannot be all of those resources at once.
- **Resource verbs would collide.** Resources use generic verbs (`get`,
  `search`, `sync`, `fetch`). The namespace turns them into specific
  names (`search_cards`, `get_listings`). Inheriting several resources would
  make their `get` and `search` methods clash.
- **They change for different reasons.** A resource changes when the API's
  endpoint changes. A namespace changes when a game gains or loses a kind
  of data, or when the user surface changes. Keeping them apart means an
  endpoint change never touches the user surface.

## Example

```python
from scrydex import Scrydex
from scrydex.lib import TCG

client = Scrydex(...)

client.pokemon                          # PokemonNamespace
client.pokemon.tcg                      # TCG.POKEMON
await client.pokemon.get_listings("base1-4")
```

## Implementation Order

Ordered so the tree stays importable after each step. Steps 2 and 3 are the
pair that cannot be split.

0. **Free the word, before anything else.** Reword `docs/resources.md:9` so
   "namespace" stops meaning the resource-attribute surface: "there is no
   `client.pokemon.cards` namespace" becomes "there are no
   `client.pokemon.cards` resource attributes", or similar. "Namespace" is
   the word this change is claiming, and it has to mean one thing before a
   class is named for it. Prose only, no code.

1. **The enum.** Rename `scrydex/lib/domains.py` -> `tcgs.py` and `Domain`
   -> `TCG`. Update `lib/__init__.py` (the star import on line 10 and
   `__all__` on line 20), the root export (`__init__.py:130`), and every
   `from scrydex.lib import Domain`: `core/domain.py:38`,
   `core/client.py:38`, `events/dispatch.py:24`, `events/models.py:20`,
   `storage/manager.py:28`, `storage/storage.py:18`,
   `storage/repositories/coverage.py:19`,
   `storage/repositories/responses.py:12`, the three migration steps
   (`v001`, `v004`), the six `<game>/domain.py`, and
   `vision/models/analysis.py:8`. Leave `.package` and its values alone.
   Verify: `pytest tests/unit`.

2. **The base classes.** `core/domain.py` -> `core/namespace.py`;
   `BaseDomain` / `CardDomain` / `ProductDomain` -> `BaseNamespace` /
   `CardNamespace` / `ProductNamespace`. Update `core/__init__.py` (the
   `from .domain import *` on line 12 and the `__all__` entries on 25-27)
   and the `TYPE_CHECKING` import in `core/resource.py:23`. Keep the base
   order on the two product games.

3. **The game namespaces.** Rename all six `<game>/domain.py` ->
   `namespace.py` and all six `<Game>Domain` -> `<Game>Namespace`, with the
   `from .domain import *` in each `<game>/__init__.py:25`, each `__all__`
   entry, the `TYPE_CHECKING` imports in each game's `cards.py`,
   `expansions.py`, `products.py` and `listings.py`, each
   `<game>/client.py`, and the twelve imports in `clients/unified.py:5-11`
   and `clients/local.py:7-12`.

   **Together with step 2.** The games subclass the bases and the clients
   import the games, so splitting 2 and 3 across commits leaves the tree
   un-importable in between.

4. **The attribute and its readers.** `domain: ClassVar[Domain]` -> `tcg:
   ClassVar[TCG]` on `BaseNamespace` and all six games, plus the six
   readers tabled above. **`core/client.py:122`'s string literal
   `"domain"` has to change in this same step** — it is not an import, so
   nothing fails at import time if it is forgotten; the event dispatcher
   just silently stops being scoped to its game. Verify with the
   game-client event tests in `tests/unit/core/test_domain_clients.py` and
   `tests/unit/events/test_dispatch.py`.

   Rename the private plumbing here too: `BaseResource._domain` ->
   `_namespace`, `BaseResource.__init__(domain=)`,
   `BaseClient._domain_map()`, `DomainClient._domain_base` ->
   `TCGClient._namespace_base` and the six assignments of it, and every
   `self._domain._request(...)` call site. `DomainClient` -> `TCGClient`
   itself belongs in step 2, with the other `core/` classes.

5. **The knock-on renames**, each independently landable once 1-4 are in:
   - the event filter (`core/client.py`, `events/dispatch.py`,
     `events/models.py`)
   - `NotFoundError.domain` and `UnsupportedLanguageError.domain`
     (`errors.py`), both staying `str`, and `path_parts`'s first return
     value (`api/utils.py`)
   - the storage layer: the `scrydex_coverage.domain` column, the
     `Coverage` dataclass field, `reindex(domain=)`, `clear(domain=)`,
     `_table`, `_entity_tables`, `stored(domain=)`, `delete_domain`, and
     the coverage SQL. **Four things land together or not at all:**
     `schema/coverage.sql`, the new `v007` step, its `registry.py` entry,
     and the `Coverage` / `StorageManager` renames — any one alone leaves
     the SQL and the Python disagreeing. The `v007` test goes in with them.
   - the model axis: `DomainModel` -> `TCGModel`, `is_domain_base` ->
     `is_tcg_base`, `lib/models/domain.py` -> `lib/models/tcg.py`, the
     seven `[D: DomainModel]` generics, the `shared.py` guard message, and
     the root and `lib` exports. Unblocked.

6. **The tests and docs.** Rename `tests/unit/core/test_domain_clients.py`
   and `tests/unit/models/test_domain_models.py`; update
   `tests/support/cases.py` (`Case.domain`, `Wired.domain`, the six
   imports, the `f"/{case.domain.domain.value}/v1"` on line 144),
   `tests/support/fakes.py` (`fake_domain`, `domain_cls`), the `DOMAINS`
   tuple and the withdrawn-names list in `tests/unit/test_surface.py`, the
   `DOMAIN_BASES` tuple and `test_is_domain_base_*` names in
   `tests/unit/models/test_model_hierarchy.py`, and the `domain` fixtures
   across `tests/unit/`. Then the thirteen `docs/*.md` step 0 did not
   touch, `README.md`, `tests/README.md`, `pyproject.toml:123`,
   `.github/ISSUE_TEMPLATE/feature_request.md`, `.claude/CLAUDE.md`,
   `examples/` (including renaming `05_domain_clients.py`) and
   `integrity/checks/`.

   The test suite imports the renamed classes directly, so `pytest
   tests/unit` is only green at the end of each of steps 1-5 if the test
   files move with them. Either fold the test edits into steps 1-5 and
   keep step 6 for the prose, or accept a red suite between steps.

## Decisions

Settled, with the reasoning kept so a later reader does not reopen them.

| Question | Decision |
|---|---|
| What `DomainClient` becomes | **`TCGClient`.** A client restricted to one TCG; the name says only which game. `NamespaceClient` would break the account notes' "Namespaces are not Clients". |
| What `DomainModel` / `is_domain_base` become | **`TCGModel` / `is_tcg_base`**, in `lib/models/tcg.py`. `TCG` in code, "game" in prose. All seven public generics rename; no aliases. |
| How the coverage column renames | **A `v007` migration, paired with the schema edit.** Not the baseline, and not a schema edit alone — pre-release databases must keep opening. With a test that upgrades a populated `v006` file. |
| Whether `NotFoundError.tcg` is retyped | **No — it stays `str`.** A path segment with no `TCG` member reaches it (`"account"`). See below. |
| Which sense of "namespace" wins | **This one.** `docs/resources.md:9` is reworded to "resource attributes" first, in step 0. |

## Open Questions

- **Retyping the error fields to `TCG`.** Decided against *for this branch*,
  and here is what would have to change for it to become possible: 404s on
  non-game paths reach `NotFoundError` through
  `api/http.py:232`, which calls `path_parts` on whatever path failed. Today
  the one such path is `/account/v1/usage` (`account/namespace.py:70`), and
  `images.scrydex.com` is not a source — `ImageClient` raises `ImageError`,
  never `NotFoundError`. Options, if the stronger typing is wanted later:
  (a) type it `TCG | None` and convert at the two raise sites, passing
  `None` for a segment with no member; (b) split the error, so a game
  lookup and an account lookup raise different classes; (c) leave it `str`
  permanently, on the grounds that the field reports what the API was asked
  for and not what the SDK believes. (a) is the one the original answer
  described, and it needs the `None` case the account path forces.

- **`client.pokemon` versus `PokemonClient`.** The clients are not
  symmetric: `Scrydex` holds namespaces as attributes, and a game client
  *is* its namespace. "A game-restricted client exposes only its own" is
  true of the methods, not of an attribute — there is no
  `PokemonClient().pokemon`. Worth saying plainly in `docs/clients.md`
  while that wording is being changed anyway, or leaving it as a
  pre-existing asymmetry.

- **`integrity/checks/cards.py:40`** passes `domain=` and `entity_type=` to
  `Finding`, which declares neither (`integrity/finding.py:6-10`). That code
  cannot run today. Out of scope — flagged so the rename is not blamed for
  it.

## Out of Scope

- Any change to what the namespace classes do, which resources they hold,
  or their method signatures.
- Changing the base-class hierarchy (`BaseNamespace` -> `CardNamespace` /
  `ProductNamespace` stays as it is today, under its new names), and the
  `ProductNamespace`-before-`CardNamespace` MRO with it.
- Exposing resources directly as the user surface
  (`client.pokemon.cards.search(...)` instead of
  `client.pokemon.search_cards(...)`). That would remove the namespace
  bases, but it changes the public API, so it is a separate decision and
  not part of a rename.
- Deriving `api_version` from the enum, or wiring it to
  `storage.API_VERSION`. Today they are two independent hard-coded
  constants, and this change leaves them that way.
- The Riftbound colour-identity `Domain`, the MTG `Domain` keyword, and
  anything naming an actual host.
