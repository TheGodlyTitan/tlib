> **Superseded — the rename is complete.** This file is the pre-change
> inventory, written before the decisions were made. `notes.md` is the
> record of what the change actually did, and it outranks this file
> everywhere the two disagree. Kept for its audit trail, not as guidance.
>
> Two coverage gaps, found while working from it: its checklist omitted
> `tests/unit/lib/` and `tests/support/payloads/` entirely, and several of
> its hit counts were too high because it predates the rename. It also
> files `tests/unit/models/test_null_lists.py` under 2A ("means a game")
> when its one hit is the Riftbound colour-identity field and belongs in
> 2C. Treat it as evidence, never as ground truth.

# Review — Domain Namespace notes vs. the codebase

Checked on 2026-12-13. Line numbers are from `src/scrydex/...` unless another
root is given, and are current as of `5d0bc5a` — the files were read in the
state that commit captured, and the key citations were re-verified against it
after it landed. **No code was changed by this review:** the working tree is
clean, and the only files written are this one and `notes.md`.

---

## 1. The doc's claims

### 1.1 The enum — **corrected (detail added)**

`scrydex.lib.Domain` exists, a `StrEnum`, in `src/scrydex/lib/domains.py:12`.
Six members, re-exported through `lib/__init__.py:10,20` and the root
`__init__.py:130`.

| Member      | Value               | Evidence              |
|-------------|---------------------|-----------------------|
| `POKEMON`   | `pokemon`           | `lib/domains.py:21`   |
| `LORCANA`   | `lorcana`           | `lib/domains.py:22`   |
| `RIFTBOUND` | `riftbound`         | `lib/domains.py:23`   |
| `GUNDAM`    | `gundam`            | `lib/domains.py:24`   |
| `ONE_PIECE` | `onepiece`          | `lib/domains.py:25`   |
| `MTG`       | `magicthegathering` | `lib/domains.py:26`   |

Every value is the API's URL path segment: `docs/api-endpoints.md:29-36`
tabulates them, and `docs/api-endpoints.md:125` confirms
`magicthegathering` for MTG. `BaseDomain._url` interpolates `self.domain.value`
directly (`core/domain.py:84`), so the value *is* the segment at runtime.

The doc did not mention:

- the module name `domains.py` (now in the Modules table, renaming to `tcgs.py`),
- the `package` property (`lib/domains.py:28-32`), `name.lower()`, which is a
  **third** name and is what table prefixes, schema filenames and client
  attributes derive from. Added a note that `package` does not change.

### 1.2 The class rename tables — **corrected**

Confirmed as named:

| Class           | File:line              |
|-----------------|------------------------|
| `BaseDomain`    | `core/domain.py:52`    |
| `CardDomain`    | `core/domain.py:203`   |
| `ProductDomain` | `core/domain.py:845`   |

All three are in one module, `src/scrydex/core/domain.py`, and are its whole
`__all__` (`core/domain.py:43-47`).

Every `<Game>Domain` and its bases:

| Class | File:line | Bases |
|---|---|---|
| `PokemonDomain`   | `pokemon/domain.py:32`   | `ProductDomain[PokemonProduct]`, `CardDomain[PokemonCard, PokemonExpansion]` |
| `OnePieceDomain`  | `one_piece/domain.py:27` | `ProductDomain[OnePieceProduct]`, `CardDomain[OnePieceCard, OnePieceExpansion]` |
| `LorcanaDomain`   | `lorcana/domain.py:25`   | `CardDomain[LorcanaCard, LorcanaExpansion]` |
| `MTGDomain`       | `mtg/domain.py:25`       | `CardDomain[MTGCard, MTGExpansion]` |
| `GundamDomain`    | `gundam/domain.py:25`    | `CardDomain[GundamCard, GundamExpansion]` |
| `RiftboundDomain` | `riftbound/domain.py:25` | `CardDomain[RiftboundCard, RiftboundExpansion]` |

**Two classes the doc missed entirely:**

- `DomainClient` (`core/client.py:645`), `BaseClient` + `BaseDomain`, the base
  of all six game clients, with the `_domain_base` ClassVar
  (`core/client.py:658`). Exported from `core/__init__.py:33`.
- `DomainModel` (`lib/models/domain.py:16`) and `is_domain_base`
  (`lib/models/domain.py:28`) — the *model* axis for "which game a model
  belongs to", generic bound of seven public shared models.

Also added: the `ProductDomain`-before-`CardDomain` base order is load-bearing
(`core/domain.py:850-852`), because `sync_catalog` exists on both bases and
co-operates through the MRO (`core/domain.py:757` and `:1054`).

### 1.3 The modules — **confirmed, list extended**

Every game has a `domain.py`. Modules whose name contains `domain`:

| Path | Means |
|---|---|
| `src/scrydex/core/domain.py` | game namespace bases → renames |
| `src/scrydex/pokemon/domain.py` | game namespace → renames |
| `src/scrydex/lorcana/domain.py` | game namespace → renames |
| `src/scrydex/mtg/domain.py` | game namespace → renames |
| `src/scrydex/gundam/domain.py` | game namespace → renames |
| `src/scrydex/one_piece/domain.py` | game namespace → renames |
| `src/scrydex/riftbound/domain.py` | game namespace → renames |
| `src/scrydex/lib/domains.py` | the game enum → renames |
| `src/scrydex/lib/models/domain.py` | the game model base → renames, name TBD |
| `src/scrydex/riftbound/enums/domain.py` | **Riftbound colour identity — stays** |

The doc's "any `scrydex/core` module named for `domain`" hedge is replaced by
the one real file. `graft/` mirrors the source tree with cards of the same
names; it is generated, so it is not listed as a rename.

### 1.4 The class attribute — **confirmed, readers listed**

`domain: ClassVar[Domain]` is declared on `BaseDomain` (`core/domain.py:60`)
and set by all six games (`pokemon/domain.py:54`, `lorcana/domain.py:38`,
`mtg/domain.py:38`, `gundam/domain.py:38`, `one_piece/domain.py:44`,
`riftbound/domain.py:38`). Readers:

| Reader | What |
|---|---|
| `core/domain.py:84` | `f"/{self.domain.value}/{self.api_version}"` |
| `core/domain.py:121` | `UnsupportedLanguageError(self.domain.value, ...)` |
| `core/client.py:122` | **`getattr(type(self), "domain", None)`** |
| `core/client.py:448` | `found[self.domain] = self` |
| `core/client.py:451` | `found[value.domain] = value` |
| `tests/support/cases.py:144` | `f"/{case.domain.domain.value}/v1"` |

`core/client.py:122` names the attribute as a **string literal**, with a
comment explaining why (`core/client.py:120-121`: `BaseClient` is constructed
before the namespace half of a `DomainClient`). A pure find-and-replace on
identifiers misses it, and nothing fails at import time if it is missed — the
event dispatcher silently loses its scope. Called out in the doc twice.

### 1.5 The resource hierarchy — **corrected**

- **There is a `BaseResource`** (`core/resource.py:33`). The doc guessed it
  and was right.
- The abstract resources are **already** named `CardsResource`,
  `ExpansionsResource`, `ProductsResource`. The doc's hedge "if the abstract
  resources are named differently today, they rename to these" is deleted:
  they do not rename at all.
- The doc **missed `ExpansionCardsResource`** (`core/cards.py:727`), a
  subclass of `CardsResource` that adds `get_by_expansion` /
  `fetch_by_expansion`. It, not `CardsResource`, is what every concrete card
  resource inherits, and it is what the `cards_resource` slot is typed against
  (`core/domain.py:232`).
- The doc **missed `PokemonListingsResource`** (`pokemon/listings.py:45`),
  which subclasses `BaseResource` directly with no abstract middle.

Concrete resources per game:

| Game | Cards | Expansions | Products | Other |
|---|---|---|---|---|
| Pokemon   | `PokemonCardsResource` (`pokemon/cards.py:17`) | `PokemonExpansionsResource` (`pokemon/expansions.py:17`) | `PokemonProductsResource` (`pokemon/products.py:17`) | `PokemonListingsResource` (`pokemon/listings.py:45`) |
| One Piece | `OnePieceCardsResource` (`one_piece/cards.py:17`) | `OnePieceExpansionsResource` (`one_piece/expansions.py:17`) | `OnePieceProductsResource` (`one_piece/products.py:17`) | — |
| Lorcana   | `LorcanaCardsResource` (`lorcana/cards.py:17`) | `LorcanaExpansionsResource` (`lorcana/expansions.py:17`) | — | — |
| MTG       | `MTGCardsResource` (`mtg/cards.py:17`) | `MTGExpansionsResource` (`mtg/expansions.py:17`) | — | — |
| Gundam    | `GundamCardsResource` (`gundam/cards.py:17`) | `GundamExpansionsResource` (`gundam/expansions.py:17`) | — | — |
| Riftbound | `RiftboundCardsResource` (`riftbound/cards.py:17`) | `RiftboundExpansionsResource` (`riftbound/expansions.py:17`) | — | — |

The "Two Hierarchies" diagram and both tables were rewritten to match, and
the product URL segment corrected from `products` to **`sealed`**
(`tests/unit/pokemon/test_resources.py:146`; `docs/api-endpoints.md:57-58`).

### 1.6 The resource slots — **corrected**

| Base | Slots | Evidence |
|---|---|---|
| `BaseDomain` | `domain`, `api_version`, `languages`, `repository` | `core/domain.py:60,63,66,77` |
| `CardDomain` | `repository_cls`, `cards_resource`, `expansions_resource` | `core/domain.py:229,232,235` |
| `ProductDomain` | `products_resource` | `core/domain.py:865` |
| `PokemonDomain` | **none** — builds `_listings` in `__init__` | `pokemon/domain.py:101-103` |

The doc said "resource slots (`cards_resource`, `expansions_resource`,
`products_resource`)" without noting that `repository_cls` sits in the same
set, or that Pokemon's listings resource has **no slot** — it is constructed
directly, so the slot pattern is not universal.

Methods per base, now tabulated in the doc:

- `CardDomain`: `get_card`, `get_all_cards`, `search_cards`,
  `get_expansion_cards`, `get_expansion`, `get_all_expansions`,
  `search_expansions`, `sync_cards`, `sync_expansions`, `sync_catalog`
  (`core/domain.py:256-843`).
- `ProductDomain`: `get_product`, `get_all_products`,
  `get_expansion_products`, `search_products`, `sync_products`,
  `sync_catalog` (`core/domain.py:874-1088`).
- `PokemonDomain`: `get_listings`, `discover_listings`, `refresh_listings`
  (`pokemon/domain.py:113,147,193`).

Handoff confirmed: `__init__` instantiates each slot onto `self._cards` /
`self._expansions` (`core/domain.py:249-250`), `self._products`
(`core/domain.py:872`), `self._listings` (`pokemon/domain.py:103`), and the
public methods read those (e.g. `core/domain.py:894`
`return await self._products.get(product_id)`).

Not in the doc: all six games restate the three `search_*` methods as
annotation-only `TYPE_CHECKING` stubs carrying `# type: ignore[override]`,
to name their own params `TypedDict` (`pokemon/domain.py:74-98`). Added.

### 1.7 URL path and version — **corrected**

- **Path segment: derived from the enum.** `BaseDomain._url` builds
  `f"/{self.domain.value}/{self.api_version}"` (`core/domain.py:84`), and
  splices a language segment in after the version when one is given
  (`core/domain.py:85-87`, resolved by `_language_path`,
  `core/domain.py:89-124`). No namespace stores its path separately.
- **Version: hard-coded, not derived.** `api_version: ClassVar[str] = "v1"`
  on `BaseDomain` (`core/domain.py:63`). Grepped: **no game overrides it.**
- **A second, unrelated version constant exists**: `API_VERSION = "v1"` in
  `storage/storage.py:33`, which stamps stored responses and discards them on
  an API bump (`storage/storage.py:245-246`). It is not wired to
  `BaseDomain.api_version`, even though both read `"v1"`. The doc said
  nothing about it; it is now named in Ownership and in Out of Scope.
- **The doc's "A namespace makes no requests itself" is wrong.**
  `BaseDomain._request` (`core/domain.py:126`) is the single funnel through
  which every API call goes, and resources call *up* into it as
  `self._domain._request(...)` — `core/cards.py:227`,
  `core/expansions.py:124`, `core/products.py:113`,
  `core/collection.py:118`, `pokemon/listings.py:235`. Storage writes, stored
  replay, the local-client refusals and the plan check all live there
  (`core/domain.py:150-201`); `docs/architecture.md:54` says the same. The
  corrected wording: the namespace's *public methods* make no requests; the
  transport funnel is on the namespace, not the resource.
- Resource side confirmed: `path: ClassVar[str]` (`core/resource.py:41`), and
  `BaseResource._url` prefixes it with the namespace's
  (`core/resource.py:53-54`).

### 1.8 The clients — **corrected**

| Client | Namespaces exposed | Evidence |
|---|---|---|
| `Scrydex` | `pokemon`, `lorcana`, `riftbound`, `gundam`, `one_piece`, `mtg` | `clients/unified.py:42-47` |
| `LocalScrydex` | the same six, same attribute names | `clients/local.py:74-79` |
| `PokemonClient` … `RiftboundClient` | **none** — the client *is* the namespace | `pokemon/client.py:13`, `core/client.py:645` |

- `LocalScrydex` checked: same six, with a `# NOTE: a seventh domain has to be
  added in both places.` comment at `clients/local.py:73`.
- **The doc's "a game-restricted client such as `PokemonClient` exposes only
  its own" is misleading.** `PokemonClient(DomainClient, PokemonDomain)`
  inherits the namespace's methods; there is no `PokemonClient().pokemon`
  attribute. Corrected in the doc, and raised as a question (§4) because
  `docs/clients.md` describes it the same way.
- **`client.account` exists today** — a `cached_property` on `BaseClient`
  (`core/client.py:174-183`) returning `AccountNamespace`. Because it is on
  the shared base, it is on **all eight** clients, `LocalScrydex` and the six
  game clients included. The doc's "non-game namespaces such as
  `client.account` sit alongside them" is true but understated the reach;
  corrected.

### 1.9 The knock-on renames — **mostly corrected**

| Doc item | Status | Evidence |
|---|---|---|
| Webhook filter `domain=` → `tcg=` | **corrected** — it is the *event* filter, not webhook config. `config/webhook.py` contains no `domain` at all. | `core/client.py:273`, `events/dispatch.py:57,80,115,130,162-165,182,224,264`, `events/models.py:67,259,270,278` |
| `NotFoundError.domain` → `.tcg` | confirmed | `errors.py:128,138,139,143` |
| `scrydex_coverage` `domain` column | confirmed, plus the primary key | `storage/schema/coverage.sql:2,4,10` |
| Import convention "domains are isolated" | **corrected** — no such string. The rule reads "no package a domain imports may import a domain" (`docs/architecture.md:34-35`); the `import-organizing` skill states it generically as `<isolated>` packages. | `docs/architecture.md:34-35,45,47`; `.claude/skills/import-organizing/SKILL.md:118-128` |
| Docs and log messages | confirmed, now enumerated by file with counts | see §2 |

Knock-on renames **the doc was missing**, now added:

- `UnsupportedLanguageError.domain` (`errors.py:368-379`) — a second error
  attribute with the same meaning.
- The public `Coverage` dataclass's `domain: str` field
  (`storage/manager.py:272`), returned by `client.storage.coverage()` and
  exported from the root (`__init__.py:122`).
- `StorageManager.reindex(domain=)` (`storage/manager.py:450`) and
  `.clear(domain=)` (`storage/manager.py:500`) — public kwargs, shown in
  `README.md:266`.
- `_table(domain, resource)` (`storage/manager.py:63`) and
  `_entity_tables(domain=)` (`storage/manager.py:599`).
- `ResponsesRepository.stored(domain=)` and `delete_domain()`
  (`storage/repositories/responses.py:129,199`).
- `CoverageRepository`'s `domain` locals and SQL
  (`storage/repositories/coverage.py:111-272`).
- `path_parts()`'s first return value (`api/utils.py:85-99`).
- `BaseResource._domain` / `__init__(domain=)` (`core/resource.py:43-50`) and
  the five `self._domain._request(...)` sites.
- `BaseClient._domain_map()` (`core/client.py:440-452`).
- `DomainClient._domain_base` (`core/client.py:658`) and six assignments.
- The `{domain}` image-URL placeholder (`images.py:46,187,297,328`) — the
  first segment of an image path is the **game** slug.
- `examples/05_domain_clients.py` (filename) and the rest of `examples/`.
- `integrity/checks/`.

---

## 2. Every `domain` hit, by category

4123 case-insensitive hits repo-wide (excluding `graft/`, `.git`, caches).
`.local/` holds 1193 of them, almost all in branch notes. Below: every hit
that is a **code identifier, string, SQL name or filename**, individually;
then prose hits grouped by file with counts, since they are mechanical.

### 2A. Means a game → renames

**The enum and its imports**

| File:line | Hit |
|---|---|
| `lib/domains.py:1,8,12,13,17,30` | module docstring, `__all__`, `class Domain(StrEnum)`, docstrings, `package` |
| `lib/__init__.py:1,3,4,5,10,20,32,33` | docstring, `from .domains import *`, `"Domain"`, `"DomainModel"`, `"is_domain_base"` |
| `__init__.py:8,9,10,25,65,66,130,144` | docstring, package-binding comment, `"Domain"`, `"DomainModel"` |
| `core/domain.py:38` | `from scrydex.lib import Domain, Language, LanguageCode` |
| `core/client.py:38` | `from scrydex.lib import Domain` |
| `events/dispatch.py:24` | `from scrydex.lib import Domain` |
| `events/models.py:20` | `from scrydex.lib import Domain, PriceType` |
| `storage/manager.py:28` | `from scrydex.lib import Domain` |
| `storage/storage.py:18` | `from scrydex.lib import Domain` |
| `storage/repositories/coverage.py:19` | `from scrydex.lib import Domain` |
| `storage/repositories/responses.py:12` | `from scrydex.lib import Domain` |
| `storage/migrations/steps/v001_reject_pre_json_entities.py:12,36` | import + `for domain in Domain:` |
| `storage/migrations/steps/v004_add_cards_includes_columns.py:13,42` | import + `for domain in Domain:` |
| `vision/models/analysis.py:8,33` | import + `game: Domain` |
| `examples/14_webhook_events.py:113,143,229,231,246,270,274` | `from scrydex.lib import Domain`, `Domain.POKEMON`, `Domain.GUNDAM` |

**The namespace classes and modules**

| File:line | Hit |
|---|---|
| `core/domain.py:1,4,43-47,52,56,57,203,206,220,845,846` | module docstring, `__all__`, the three class statements and their docstrings |
| `core/__init__.py:1,3,5,8,12,25,26,27,33` | docstring, `from .domain import *`, `"BaseDomain"`, `"CardDomain"`, `"ProductDomain"`, `"DomainClient"` |
| `core/resource.py:1,4,23,34,36,43,47,48,53,54` | docstring, `from .domain import BaseDomain`, `_domain`, `__init__(self, domain)`, `self._domain._url` |
| `core/client.py:1,4,29,48,67,70,71,119-122,400,409,416,417,419,428,437,440,441,446,447,448,450,451,645-670` | `from .domain import BaseDomain`, `"DomainClient"`, `_domain_map`, `_domain_base`, the `getattr(..., "domain", ...)` |
| `core/cards.py:227` + 11 prose | `self._domain._request(...)` |
| `core/expansions.py:124` + 11 prose | `self._domain._request(...)` |
| `core/products.py:113` + 10 prose | `self._domain._request(...)` |
| `core/collection.py:118` + 2 prose | `resource._domain._request(...)` |
| `pokemon/domain.py` (13) | `PokemonDomain`, `domain: ClassVar[Domain] = Domain.POKEMON` (:54), docstring |
| `lorcana/domain.py` (7), `mtg/domain.py` (7), `gundam/domain.py` (7), `riftbound/domain.py` (7), `one_piece/domain.py` (11) | same shape |
| `<game>/__init__.py` ×6 (7-8 each) | `from .domain import *`, `"<Game>Domain"`, docstrings |
| `<game>/cards.py:9`, `<game>/expansions.py:9` ×6 | `from .domain import <Game>Domain` |
| `<game>/client.py:5` ×6 plus `_domain_base =` | `from .domain import <Game>Domain` |
| `pokemon/listings.py:30` + 3 prose | `from .domain import PokemonDomain`, `self._domain._request` (:235) |
| `pokemon/products.py:9`, `one_piece/products.py:9` | `from .domain import <Game>Domain` |
| `clients/unified.py:1,5-11,23,42-47` (14) | the six imports and constructions |
| `clients/local.py:7-12,28,31,73-79` (14) | the same six |
| `clients/__init__.py:3,4` | docstring on import direction |

**The model axis**

| File:line | Hit |
|---|---|
| `lib/models/domain.py:11,12,16,17,19,21,28,29,31,32,48` | `DomainModel`, `is_domain_base` and docstrings |
| `lib/models/__init__.py:3,4,6,10,17,18` | `from .domain import *`, `__all__` |
| `lib/models/base.py:21,22,25` | docstring naming the three axes |
| `lib/models/entity.py:1,22,24,25,26,27,29,36,41,46,51` | docstrings |
| `lib/models/shared.py:1,4,5,6,7,11,12,19,31,43,47,51,53,54,55,65,76,82,88,91,92,95,97,99,100,108` | `from .domain import is_domain_base`, the `domain` local, the guard message, the registry |
| `models/card_image.py:6,14,17` | `[D: DomainModel]` |
| `models/card_marketplace.py:6,14` | `[D: DomainModel]` |
| `models/card_price.py:13,22,50` | `[D: DomainModel]` |
| `models/card_variant.py:6,18,21-36` | `[D: DomainModel, V: ScrydexEnum]` |
| `models/pop_report.py:4,13,28,44` | `[D: DomainModel]` ×2 |
| `models/price_trend.py:3,11` | `[D: DomainModel]` |
| `models/__init__.py:4,5` | docstring |
| `<game>/models/base.py` ×6 (5 each) | docstrings only — `PokemonModel` etc. carry no "domain" in their names |

**Errors**

| File:line | Hit |
|---|---|
| `errors.py:128,129,138,139,143` | `NotFoundError(domain, resource, id)`, `self.domain`, message |
| `errors.py:354-395` | `UnsupportedLanguageError(domain, ...)`, `self.domain`, message, docstrings |

**Events**

| File:line | Hit |
|---|---|
| `events/dispatch.py:48,49,50,57,80,81,110,111,112,115,116,130,141,142,143,152,162,164,165,182,224,240,241,242,264` | `_Handler.domain`, `match`, `EventDispatcher.__init__(domain=)`, `self._domain`, `add(domain=)`, `on(domain=)`, the `"domain= is not accepted here"` string |
| `events/models.py:4,67,68,70,151,259,261,262,270,278` | `Event.domain`, `Domain(slug)`, the `"names no domain this SDK knows"` log |

**Storage**

| File:line | Hit |
|---|---|
| `storage/schema/coverage.sql:2,4,10` | the `domain` column, its comment, the primary key |
| `storage/schema/entities.sql:2,7,23` | prose; `001-collapse-per-domain-copies.md` is a historical filename |
| `storage/schema/pokemon.sql:5,40`, `one_piece.sql:5` | prose |
| `storage/manager.py:15,28,56,58,63,64,69,70,79,86,106,107,250,254,255,260,272,340,346,349,354,450,465,466,476,483,500,501,510,511,520,528,532,537,574,575,583,599,601,604,607,612,613,623,638,645,646,651,656,660` (50) | `_table(domain, …)`, `Coverage.domain`, `reindex(domain=)`, `clear(domain=)`, `_entity_tables(domain=)`, the SQL and the `"every domain"` log |
| `storage/repositories/coverage.py:19,44,47,90,111,115,116,155,158,160,193,198,202,208,219,224,232,239,240,269,272` (21) | `domain` locals, the SQL columns, `clear_feature(domain=)` |
| `storage/repositories/responses.py:12,106,109,129,145,146,163,171,199,200,205,206,216` (13) | `stored(domain=)`, `delete_domain()`, `LIKE f"/{domain.value}/%"` |
| `storage/repositories/entities.py:1,3,7,8,162,181,184,188,200,253,738` (11) | prose and docstrings |
| `storage/repositories/base.py:33`, `storage/repositories/__init__.py:1,3` | prose |
| `storage/storage.py:37,41,42,44,54,56,201,202,206,208,210` (12) | the per-`Domain` schema render, `f"{domain.package}.sql"` |
| `storage/migrations/steps/v002_drop_pre_expansion_coverage.py:2` | prose |

**API layer**

| File:line | Hit |
|---|---|
| `api/utils.py:85,88,99` | `path_parts` returning the domain segment |
| `api/http.py:10,59` | `BaseDomain._request` reference, "Domain-agnostic" |

**Images (the `{domain}` placeholder, which is the game slug)**

`images.py:46,187,297,328` — plus `images.py:11` prose.

**Query**

`query/query.py:54,77,333` — prose.

**Vision / lib misc**

`vision/__init__.py:1`, `vision/types.py:21`, `lib/aliases.py:5`,
`lib/sync.py:25,27`, `lib/common/__init__.py:1`,
`lib/common/language.py:13,37`, `mtg/models/expansion.py:20`,
`gundam/models/card_variant.py:17` — prose.

**Tests** (1084 hits; identifier-level groups)

| File | What |
|---|---|
| `tests/support/cases.py` (25) | the six `<Game>Domain` imports (:21-31), `Case.domain: type[BaseDomain]` (:110), the six `Case(...)` rows (:117-122), `f"/{case.domain.domain.value}/v1"` (:144), `Wired.domain` (:174,191,195,199), `from support.fakes import fake_domain` (:32) |
| `tests/support/fakes.py` (8) | `fake_domain` (:30,103), `domain_cls` (:104,128), `BaseDomain` import (:23) |
| `tests/unit/core/test_domain_clients.py` (45) | **filename renames** |
| `tests/unit/models/test_domain_models.py` (18) | **filename renames** |
| `tests/unit/test_surface.py` (45) | `DOMAINS` tuple (:48-54), `PACKAGES` (:60), the withdrawn-names list including `"BaseDomain"`, `"CardDomain"`, `"DomainClient"` (:160-163), `DomainModel` (:42 and throughout), `test_the_shared_layer_imports_no_domain_and_no_client` (:225), `import_module(f"scrydex.{domain}.enums")` (:151) |
| `tests/unit/models/test_model_hierarchy.py` (113) | `DomainModel`, `is_domain_base`, `DOMAIN_BASES`, `test_is_domain_base_*` |
| `tests/unit/clients/test_unified.py` (40) | `Domain`, `getattr(unified, domain.package)` (:108-227) |
| `tests/unit/pokemon/test_resources.py` (150) | the `domain` fixture, `getattr(domain, attr)` (:150) |
| `tests/unit/pokemon/test_listings.py` (89), `test_products.py` (45), `test_languages.py` (21) | `domain` fixtures |
| `tests/unit/one_piece/test_products.py` (57) | `domain` fixture |
| `tests/unit/core/test_cards.py` (36), `test_expansions.py` (20), `test_collection.py` (21), `test_mtg_streaming.py` (20), `test_mtg_expansion_streaming.py` (15), `test_client.py` (6) | fixtures and `BaseDomain` |
| `tests/unit/query/test_card_search.py` (47), `test_routing.py` (25), `test_resource_search.py` (21), `test_params.py` (2), `test_lucene.py` (1) | fixtures |
| `tests/unit/storage/test_coverage.py` (51), `test_repositories.py` (32), `test_schema.py` (24), `test_manager.py` (9) | the `domain` column and kwargs |
| `tests/unit/lib/test_sync.py` (30), `test_enums.py` (13), `test_common.py` (2), `test_aliases.py` (2) | `Domain` |
| `tests/unit/events/test_dispatch.py` (10), `test_models.py` (7) | the `domain=` filter |
| `tests/unit/api/test_status_errors.py` (2), `tests/unit/clients/test_local.py` (1), `tests/unit/account/test_plans.py` (1), `tests/unit/models/test_null_lists.py` (1), `tests/unit/test_images.py` (1) | incidental |
| `tests/integration/test_refresh.py` (15), `tests/integration/conftest.py` (1) | integration tier |
| `tests/README.md` (10) | prose |

**Docs, examples, packaging, meta** — all prose, all rename:

`docs/models.md` (62), `docs/architecture.md` (42), `docs/resources.md` (30),
`docs/clients.md` (29), `docs/cache.md` (23), `docs/testing.md` (17),
`docs/api-endpoints.md` (16), `docs/queries.md` (12), `docs/errors.md` (10),
`docs/usage.md` (4), `docs/distribution.md` (3), `docs/images.md` (3),
`docs/config.md` (2), `docs/http.md` (1), `README.md` (11),
`pyproject.toml:123`, `.github/ISSUE_TEMPLATE/feature_request.md` (4),
`.claude/CLAUDE.md` (3), `examples/05_domain_clients.py` (3 + filename),
`examples/06_syncing_data.py` (4), `examples/10_type_library.py` (4),
`examples/11_base_models.py` (9, incl. `describe_domain`),
`examples/14_webhook_events.py` (26),
`integrity/checks/cards.py` (5), `integrity/checks/expansions.py` (4).

### 2B. Means a host → intended keeps

| File:line | Hit |
|---|---|
| `images.py:39` | `IMAGE_HOST = "images.scrydex.com"` |
| `images.py:11`, `api/http.py:59` prose about `api.scrydex.com` | the host sense |
| `docs/images.md`, `docs/http.md`, `docs/distribution.md` prose naming the two hosts | the host sense |

Note: the `{domain}` **placeholder** in `images.py` is *not* a host — the path
segment it names is the game slug. Classified under 2A and listed in the doc
as a rename to `{tcg}`.

### 2C. Something else

| File:line | What it is |
|---|---|
| `riftbound/enums/domain.py:8,12,13` | `class Domain(ScrydexEnum)` — a **Riftbound card's colour identity** (`COLORLESS`, `ORDER`, `CHAOS`, `BODY`, `MIND`, `CALM`, `FURY`). A game-rules term, not a game and not a host. **Stays.** |
| `riftbound/enums/__init__.py:8,20` | re-export of that enum. Stays. |
| `riftbound/__init__.py:30` | `"Domain"` in `__all__` — this is the colour enum, so `scrydex.riftbound.Domain` is a public name that **does not** change, while `scrydex.riftbound.RiftboundDomain` (line 45) does. |
| `riftbound/models/card.py:8,45,46` | `domain: Domain \| None` and `domains: ListOrEmpty[Domain]` — the API's own field names for colour identity. Stays. |
| `riftbound/params.py:19,46,47` | the matching search params. Stays. |
| `mtg/enums/keyword.py:438` | `DOMAIN = "Domain"` — the **Magic: The Gathering keyword ability**. Stays. |
| `storage/schema/entities.sql:7` | references `docs/proposals/v4/complete/001-collapse-per-domain-copies.md`, a historical proposal filename. A completed record; renaming it would rewrite history. |
| `integrity/checks/cards.py:40` | passes `domain=` (and `entity_type=`) to `Finding`, which declares neither (`integrity/finding.py:6-10`). **Pre-existing: this code cannot run.** Not caused by and not fixed by this rename. |
| `docs/resources.md:9` | "there is no `client.pokemon.cards` namespace" — uses **"namespace"** for the resource-attribute idea, colliding with this doc's new meaning of the word. A doc conflict, not a `domain` hit. |
| `CLAUDE.md`'s `docs/_reference/` | The project instructions describe `docs/_reference/` as the twelve-document specification; the tree has fourteen flat `docs/*.md` and no `_reference/`. Noted so the doc's citations point at the files that exist. |

Renaming the game enum to `TCG` **removes a genuine collision**:
`scrydex.lib.Domain` and `scrydex.riftbound.Domain` are two unrelated enums
with the same name today, and `vision/models/analysis.py:33` already sidesteps
it by naming its field `game: Domain`.

### 2D. Dynamic / string-built names a find-and-replace misses

| Site | What |
|---|---|
| `core/client.py:122` | `getattr(type(self), "domain", None)` — **the attribute as a string.** The highest-risk item: silent failure, not an ImportError. |
| `core/client.py:417` | `getattr(domain, "repository", None)` |
| `events/models.py:259` | `Domain(slug)` from a webhook payload |
| `storage/manager.py:86` | `f"scrydex_{Domain(domain).package}_{entity}"` |
| `storage/storage.py:201-210` | `for domain in Domain:` rendering schema, `schema_dir / f"{domain.package}.sql"` |
| `storage/migrations/steps/v001…:36`, `v004…:42` | `for domain in Domain:` → `f"scrydex_{domain.package}_cards"` |
| `lib/models/shared.py:91-108` | `__class_getitem__` guard + registry keyed on the game base |
| `tests/unit/clients/test_unified.py:108,115,125,126,150,154,227` | `getattr(unified, domain.package)` |
| `tests/unit/test_surface.py:151` | `import_module(f"scrydex.{domain}.enums")` |
| `tests/unit/pokemon/test_resources.py:150` | `getattr(domain, attr)` over `_cards`/`_expansions`/`_listings`/`_products` |

All of these route through `TCG.package` or a package directory name, **and
neither changes**, so the only real trap is `core/client.py:122`. No entry
points, plugin registries or `setattr` name-building anywhere
(`pyproject.toml` has no `[project.entry-points]`).

### 2E. Public names that change

Listed in the doc under "Public names that change". The SDK is unreleased, so
no compatibility aliases — confirmed against the account-usage notes, which
set the same precedent ("The SDK is unreleased, so the old locations get no
compatibility re-exports").

---

## 3. Conflicts with the other notes

The task names `.local/v5/account-usage/notes.md`; that path does not exist.
The file is `.local/branches/__completed__/account-usage/notes.md` — the
account-usage work is **complete and shipped**: `src/scrydex/account/` holds
`namespace.py`, `plan.py` and `usage.py` as the notes specify.

| # | Conflict | Detail |
|---|---|---|
| 1 | **"Namespaces are not Clients"** vs `DomainClient` | The account notes define "Client" as "an entry point the user constructs (`Scrydex`, `PokemonClient`)" and say `AccountNamespace` is only reached through `client.account`, so it is not a Client. But `PokemonClient(DomainClient, PokemonDomain)` makes a game namespace **literally half of a client** — the namespace class *is* in the user's constructor. Renaming `PokemonDomain` to `PokemonNamespace` makes a class named `…Namespace` a base of a class named `…Client`, which the account rule reads as a contradiction. Not resolvable by renaming; recorded as an open question. |
| 2 | **`AccountNamespace` is unadvertised; `<Game>Namespace` is exported** | `account/__init__.py:14-19` deliberately leaves `AccountNamespace` out of `__all__` ("bound and unadvertised … never constructed"). Each `<game>/__init__.py` **does** export its `<Game>Domain` (e.g. `pokemon/__init__.py:64`), because it *is* constructed as half of `PokemonClient`. So the two namespaces follow opposite export rules. Consistent with the code, but the doc should not imply uniformity, and it now does not. |
| 3 | **`AccountNamespace` has no namespace base** | It subclasses nothing (`account/namespace.py:31`), takes `client` in `__init__` like `BaseDomain` does, but shares no base with it. The doc's hierarchy diagram would put `AccountNamespace` nowhere. No conflict in the rename; worth knowing that "every area has a namespace" does not mean "every namespace has a base". |
| 4 | **The account notes use "domain" in the old sense** | `.local/branches/__completed__/account-usage/notes.md:8` — "if the account domain grows with more endpoints". A completed record, so not edited; flagged only so the two documents are not read as disagreeing about the word. |
| 5 | **Migration Baseline has not happened** | `.local/branches/migration-baseline/notes.md` says pre-release migrations get squashed into `0001_initial.sql` at release. The domain-namespace doc leaned on that for the `scrydex_coverage.domain` column — but `storage/migrations/steps/` still holds `v001`–`v006`, and the live schema is `storage/schema/coverage.sql`. Raised as a question (§4). |
| 6 | **No other branch note uses "namespace"** | Grepped `.local/branches/*/notes.md`: only `domain-namespace` and the completed `account-usage` use the word, so nothing else needs reconciling. `TCG` as an identifier is unused anywhere in `src/` (only "Pokemon TCG" prose in the enum docstrings), so the name is free. |

---

## 4. Questions — asked, and answered

All five were answered on 2026-12-13 and are recorded in the notes under
**Decisions**. Q4 resolved to its *second* branch, against the first reading;
the evidence is under that question. Two items (Q6, Q7) were never blocking
and stay open.

**Q1 — What does `DomainClient` become?** → **`TCGClient`.**
*Found:* `core/client.py:645`, `BaseClient` + `BaseDomain`, with
`_domain_base: ClassVar[type[BaseDomain]]` (`:658`) and six subclasses. It is
exported from `core/__init__.py:33` and asserted absent from the root
(`tests/unit/test_surface.py:163`).
*Decided:* `TCGClient` — a client limited to one TCG, the name saying only
which game. `NamespaceClient` was rejected for breaking the account notes'
"Namespaces are not Clients". Knock-on, decided here rather than escalated
because it is private and reversible: `_domain_base` → `_namespace_base`,
named for what it holds (`type[BaseNamespace]`) rather than for the class it
sits on.

**Q2 — What do `DomainModel` and `is_domain_base` become?** →
**`TCGModel` / `is_tcg_base`.**
*Found:* `lib/models/domain.py:16,28`, public at `scrydex.DomainModel`
(`__init__.py:144`) and `scrydex.lib.is_domain_base` (`lib/__init__.py:33`),
and the generic bound of seven shared models in `scrydex.models`.
*Decided:* `TCGModel`, `is_tcg_base`, and `lib/models/domain.py` →
`lib/models/tcg.py`. `TCG` in code, "game" in prose. All seven generics
rename, no aliases. Step 5 unblocked. Two extras found while writing it up
and folded into the notes: the user-visible `TypeError` message at
`lib/models/shared.py:99-100` ("takes a domain base such as PokemonModel"),
and the `DOMAIN_BASES` / `test_is_domain_base_*` names in
`tests/unit/models/test_model_hierarchy.py`.

**Q3 — How does the `scrydex_coverage.domain` column rename land?** →
**A `v007` migration.**
*Found:* `storage/schema/coverage.sql:2` and the primary key on `:10`; the
baseline squash has not happened (`storage/migrations/steps/` holds v001–v006).
*Decided:* `ALTER TABLE scrydex_coverage RENAME COLUMN domain TO tcg` as
`v007`, paired with the `coverage.sql` edit — not the baseline, and not a
schema edit on its own, because pre-release databases must keep opening.

Verified while specifying it, all now in the notes:

- `ScrydexStorage._init_schema` runs `upgrade(conn)` **before**
  `_load_schema(conn)` (`storage/storage.py:189`), so the pairing is safe
  both ways: on a new file the step finds no table and `coverage.sql`
  creates it as `tcg`; on a `v006` file the step renames and
  `CREATE TABLE IF NOT EXISTS` is a no-op.
- `v006_add_metadata_schema_version.py` is the exact template — a
  `columns(conn, table)` guard then one `ALTER TABLE` — and the empty
  frozenset `columns()` returns for a missing table covers the new-file
  case with no extra branch.
- `RENAME COLUMN` carries `PRIMARY KEY (domain, resource, expansion_id)`
  (`storage/schema/coverage.sql:10`) over with it, so the key needs no
  separate step.
- Registering it in `registry.py` moves `SCHEMA_VERSION` to `7`; the
  registry's contiguity check (`registry.py:38-46`) and
  `test_every_step_module_is_registered_under_its_number`
  (`tests/unit/storage/test_migrations.py:49`) both enforce that.
- The populated-upgrade test you asked for has a precedent to copy:
  `test_the_includes_columns_are_added_and_existing_rows_read_zero`
  (`tests/unit/storage/test_migrations.py:93-121`) builds the old table,
  inserts a row, calls `upgrade(conn)`, then asserts on both the columns
  and the surviving row.

**Q4 — Does `NotFoundError.domain` become `.tcg`, and does its type change?**
→ **Renamed; stays `str`.** This is the one answer that went to its second
branch.

*What the condition turned on:* `TCG` **is** a `StrEnum` whose values are the
URL path segments, so the first branch looked like the live one. But the
second clause — "or any path segment has no matching member" — holds:

```
/pokemon/v1/cards/me1-1        -> pokemon            -> Domain.POKEMON
/magicthegathering/v1/cards/x  -> magicthegathering  -> Domain.MTG
/account/v1/usage              -> account            -> NO MEMBER
```

`api/http.py:232` raises `NotFoundError(*path_parts(path))` on a 404 for
**any** path it was given, and `AccountNamespace.get_usage` sends
`/account/v1/usage` through that same `ScrydexHTTP.get`
(`account/namespace.py:70`). So `"account"` reaches the field and
`TCG("account")` is a `ValueError`. Images are not a second source —
`ImageClient` raises `ImageError`, never `NotFoundError`.

Per your instruction, the field is renamed and left `str`, and the retype is
an Open Question in the notes — with the `None` case the account path forces
written into it, since `TCG | None` was the shape you described and `None` is
exactly what that path needs.

**Q5 — "Namespace" already means something else in `docs/resources.md`.** →
**Keep "namespace"; reword the doc first.**
*Found:* `docs/resources.md:9`, "there is no `client.pokemon.cards`
namespace", which uses the word for exactly the resource-attribute surface
this doc puts out of scope.
*Decided:* "namespace" means the namespace layer and nothing else;
`docs/resources.md:9` is reworded to "resource attributes" or similar. Because
it has to happen before a class is named for the word, it is now **step 0** of
the Implementation Order rather than part of the step 6 docs sweep.

**Not done:** I have not edited `docs/resources.md`. The brief for this review
fixed the scope at the two `.local/` files, and nothing has lifted that, so
the reword is recorded as step 0 instead of applied. It is one sentence — say
the word and I will make it.

**Q6 — Should the client asymmetry be written down?** *(open, not blocking)*
*Found:* `Scrydex` / `LocalScrydex` hold namespaces as attributes
(`clients/unified.py:42-47`, `clients/local.py:74-79`); a game client *is* its
namespace (`pokemon/client.py:13`). `docs/clients.md:14-15` and `:52` describe
it as "the same domain class behind a narrower surface", which is accurate but
reads like the client holds one.
*Options:* (a) clarify it in `docs/clients.md` during step 6, since that
wording is being touched anyway; (b) leave it — it is pre-existing and not
caused by the rename.

**Q7 — `api_version` has two unrelated homes.** *(open, not blocking)*
*Found:* `BaseDomain.api_version = "v1"` (`core/domain.py:63`) and
`storage.API_VERSION = "v1"` (`storage/storage.py:33`). The second decides
when stored responses are discarded (`storage/storage.py:245-246`); the first
builds URLs. Both read `"v1"`, neither reads the other.
*Options:* (a) leave both — I put it in Out of Scope as a rename-only change;
(b) note it as follow-up work. Flagged because the doc's Ownership section
claims the namespace owns "the API version", and there is a second owner.
