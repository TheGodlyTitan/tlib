# scrydex-rewrite: plan

Written 2026-12-25 against commit `5999c72`. Status: **approved 2026-12-25 with every default in section 7**, models, reviewers and environment included. Design notes and layout are left to the builder's judgement, as long as the rewrite uses Endpoint and improves on the original; section 5's suggestions stand.

Companion files: [gaps.md](gaps.md) (Endpoint gaps) and [scrydex-bugs.md](scrydex-bugs.md) (bugs in the current SDK).

## 1. Summary

- Endpoint can carry the whole HTTP side: requests, credentials, retries, timeouts, the credit-cap latch and the image host. I tested each of these against Endpoint's mock transport.
- Endpoint does not cover the part that makes Scrydex an SDK: keep the paid response, answer from it later, and read each record on its own. That stays in scrydex, and it accounts for the top-ranked gaps.
- 11 gaps are recorded. None blocks the build.
- 11 bugs in the current SDK are reproduced. The worst: after a price webhook or an expired `entity_ttl`, a read returns the old stored price as if it were fresh.
- No new Endpoint bug was found, so nothing was filed in its registry.

### Baselines

| Check | Result |
|---|---|
| `scrydex` `tests/unit`, Python 3.14.7 | 2,010 passed, 2 skipped |
| `endpoint` `tests` + `examples`, Python 3.14.7, httpx2 2.18.2 | 4,223 passed, 1 skipped |
| Live tests, type checkers, linters, Python 3.12 | Not run |

The system Python has no `httpx2`, so Endpoint was tested in a temporary environment outside the project.

## 2. Design

One rule: **Endpoint sends, scrydex remembers.**

```text
client.pokemon.get_card(id)
  Namespace      public methods, one class per game
  Resource       storage first, then coverage, then fetch
  Fetcher        stored body -> plan check -> Endpoint operation -> save raw body -> decode
  Endpoint       build, sign, send, retry, time out, judge the status
```

- Endpoint operations return `Response`, not a model. Scrydex saves the body, then validates each record. A typed `Page[Card]` loses the whole paid page when one record is bad (GAP-02, GAP-03).
- Pages are walked with Endpoint's public `paginate_async` and a counter, because the walk ends on records held (GAP-06).
- Namespaces are plain classes that use mounted Endpoint resources. An Endpoint client cannot also be a component, and a component cannot see its client (GAP-07, GAP-08).
- One function turns Endpoint errors into scrydex errors (GAP-04).
- Only names exported by `endpoint` and `endpoint.testing` are used.

### Package layout

One class or responsibility per module. The package sits beside the current one, which is not touched.

```text
scrydex-rewrite/
├── pyproject.toml        depends on endpoint, pydantic, aiosqlite
├── src/scrydex/
│   ├── api/              Endpoint side: client, auth, resources, error translation, credit cap
│   ├── fetch/            fetcher, stored response, page walk
│   ├── resources/        cards, expansions, products, listings
│   ├── clients/          runtime base, unified, local, game
│   ├── account/          plan, usage
│   ├── storage/          connection, schema, migrations, repositories, manager
│   ├── query/            terms, Lucene, SQL, results
│   ├── events/           signature, receiver, models, dispatch
│   ├── images/           client, cache
│   ├── config/  lib/  models/  utils/  errors.py  vision.py
│   └── pokemon/ mtg/ lorcana/ one_piece/ gundam/ riftbound/
└── tests/
    ├── unit/             mirrors src
    ├── parity/           one scenario run against both SDKs
    └── support/          payloads and fakes
```

## 3. Parity checklist

**Endpoint**: ✅ supported, 🟡 partial, ❌ missing, — not Endpoint's job. **Stage** refers to section 4.

### Clients and lifetime

| | Feature | Endpoint | How | Stage |
|---|---|---|---|---|
| [x] | `Scrydex` with `pokemon`, `mtg`, `lorcana`, `one_piece`, `gundam`, `riftbound` | ✅ | Mounts under plain namespaces | 7 |
| [x] | `PokemonClient`, `MTGClient`, `LorcanaClient`, `OnePieceClient`, `GundamClient`, `RiftboundClient`: client and namespace in one | ❌ | Composition, GAP-07 | 4, 7 |
| [x] | `LocalScrydex`: no session, no credentials | — | An Endpoint client that never sends | 7 |
| [x] | `async with`, `start()`, `close()`; entry reads the plan and proves the credentials | ✅ | Wraps `AsyncClient.close` | 2 |
| [x] | `run()`, `config`, `plan`, `storage`, `account`, `images` | — | Scrydex | 2–9 |
| [x] | `require(*features)`, `PlanAccessError` and `UnknownPlanError` before sending | — | In the fetcher | 2 |

### HTTP

| | Feature | Endpoint | How | Stage |
|---|---|---|---|---|
| [x] | `X-Api-Key`, `X-Team-ID`, `Accept`; never sent to another host | ✅ | A small `Auth` class | 2 |
| [x] | Base URL and timeout from config | ✅ | `host=`, `timeout=` | 2 |
| [x] | Retry lost connections and 429 only, 0.5 s doubling to 8 s, full jitter | ✅ | `RetryPolicy(statuses={429}, max_delay=8)` | 2 |
| [x] | `Retry-After` over 8 s raises at once | ✅ | Tested | 2 |
| [x] | Credit cap latch, with `/account/v1/usage` exempt | ✅ | `on_request`; tested, nothing is sent | 2 |
| [x] | `error` as text or as `{message, code}` | ✅ | `error_message`, `Response.error_body` | 2 |
| [x] | Scrydex exceptions for every failure | 🟡 | Statuses only, GAP-04, GAP-05 | 2 |
| [x] | Raw body and `fetched_at` kept before validation | ❌ | GAP-01, GAP-02 | 2, 4 |
| [x] | `transport=` for tests | ✅ | `AsyncMockTransport`, GAP-11 for paged routes | 2 |

### Namespace, every game

| | Methods | Endpoint | How | Stage |
|---|---|---|---|---|
| [x] | `get_card`, `get_expansion` with `pop_reports`, `raw_prices`, `graded_prices` where they apply | ✅ | Operation plus fetcher | 4 |
| [x] | `get_all_cards`, `get_all_expansions`, `get_expansion_cards`, `limit` | 🟡 | GAP-06 | 4 |
| [x] | A whole page is stored before any record is yielded | ❌ | GAP-01, GAP-03 | 4 |
| [x] | `search_cards`, `search_expansions` with `local=`, `limit=` | ✅ | `q` is an ordinary parameter | 5 |
| [x] | `sync_cards`, `sync_expansions`, `sync_catalog`, `max_age`, `SyncResult` | — | Scrydex | 6 |
| [x] | `get_product`, `get_all_products`, `get_expansion_products`, `search_products`, `sync_products` (Pokémon, One Piece) | ✅ | Mounted only where served | 6 |
| [x] | `UnsupportedResourceError`, `UnsupportedLanguageError` | — | Scrydex | 6 |
| [x] | Typed search keywords per game | — | `Unpack[...Params]` stubs | 5, 7 |

### Pokémon only

| | Feature | Endpoint | How | Stage |
|---|---|---|---|---|
| [x] | `en` and `ja` path segment | 🟡 | A second mount, GAP-10 | 6 |
| [x] | `get_listings`, `discover_listings`, `refresh_listings`, `ListingSort` | ✅ | Operation plus snapshots | 6 |

### Storage and query

| | Feature | Endpoint | How | Stage |
|---|---|---|---|---|
| [x] | Response replay, `endpoint_ttl`, `entity_ttl` | ❌ | GAP-01 | 3, 4 |
| [x] | Card, expansion, product, price, pop report, listing and coverage rows; `get_prices`, `get_pop_reports` | — | Scrydex | 3 |
| [x] | `stats`, `coverage`, `prune`, `reindex`, `clear`, `vacuum` | — | Scrydex | 3 |
| [x] | API-version check, single writer, lazy open; one schema, with migrations deferred until there is a second | — | Scrydex | 3 |
| [x] | `exact startswith endswith contains gt gte lt lte between after before any_of none_of has_all exists missing term` | — | Scrydex | 5 |
| [x] | Rendering to `q` and to SQL; `QueryError` suggestions | — | Scrydex | 5 |
| [x] | `SearchResults`: `source`, `total_count`, `as_of`, `complete`, `to_list`, `first` | — | Scrydex | 5 |
| [x] | `local=None` routing by coverage | — | Scrydex | 5 |

### Account, webhooks, images

| | Feature | Endpoint | How | Stage |
|---|---|---|---|---|
| [x] | `account.get_usage`, `account.resolve_plan`, `Plan`, `Feature` | ✅ | Operation | 2 |
| [x] | Signature check, `parse` | ❌ | GAP-09 | 8 |
| [x] | Receiver: size, time and connection limits, repeated deliveries | — | Belongs in the SDK, not Endpoint | 8 |
| [x] | `event(...)`, `dispatch`, the six `on_*` handlers, `tcg=` and `expansion_ids=` filters | — | Scrydex | 8 |
| [x] | Rows marked stale before handlers run | — | Scrydex | 8 |
| [x] | `images.get_bytes`, `download`, `prune`, `aclose`, also on `LocalScrydex` | ✅ | A second client without credentials; `AsyncStream` | 9 |
| [x] | Image host check, redirects included | ✅ | `on_request` sees every hop; tested | 9 |

### Shared types

| | Feature | Endpoint | How | Stage |
|---|---|---|---|---|
| [x] | Models and enums for six games, `ScrydexEnum`, `ListOrEmpty`, `StrList`, `ApiDate`, `SharedModel` | — | `PydanticAdapter` decodes the envelope | 1 |
| [x] | `scrydex.vision` response models | — | Scrydex | 1 |
| [x] | `ScrydexConfig` and sections, `from_dict`, `from_json`, `generate_json`, `credentials`, environment and `.env` | — | Scrydex | 1 |
| [x] | Every exception class and its attributes | 🟡 | GAP-04 | 1, 2 |
| [x] | `setup_logging`, every name in `scrydex.__all__` | — | Checked by a surface test | 1, 10 |

## 4. Build stages

Each stage ends with its tests passing, `gaps.md` updated and a review by a separate Opus agent.

| # | Stage | Proof that it works | Model |
|---|---|---|---|
| 1 | **Foundations.** Package, config, errors, enums, models, params, plan table | Ported config, model and enum tests; every recorded payload validates | Sonnet |
| 2 | **HTTP on Endpoint.** Client, auth, retries, credit cap, error translation, usage, plan read | Same requests, waits and exceptions as the old `test_http` cases; one loopback test; no key in logs or errors | Opus |
| 3 | **Storage.** Connection, schema, migrations, repositories, manager | Ported storage tests, plus sealed and language paths in `prune`, `reindex` and `coverage` | Opus |
| 4 | **Pokémon reads.** Fetcher, page walk, cards, expansions | One bad record keeps the page; short pages; abandoned walks; stale rows are bought again. **First parity run** | Opus |
| 5 | **Query and search.** Terms, renderers, results, routing | Ported query tests; same `q` text and SQL from both SDKs | Sonnet |
| 6 | **Syncs, products, listings, languages** | Request counts, coverage rows and `max_age` match the old SDK | Opus |
| 7 | **Other five games, `Scrydex`, `LocalScrydex`** | The shared contract tests run for all six games; the local client opens no session | Sonnet |
| 8 | **Webhooks** | Signature, limits and dispatch tests over a real local socket; the bug cases | Opus |
| 9 | **Images** | Foreign redirect refused, size cap, atomic writes, no credentials sent | Sonnet |
| 10 | **Close.** Surface test, docs, examples, full parity run, ranked gap summary | Every checklist row is ticked or deferred with a reason | Sonnet; Opus for the gap summary |

**Parity run.** A local HTTP server answers both SDKs with the same recorded payloads, each SDK in its own process and environment. A scenario compares requests sent, results, errors, stored rows and the number of billed calls. Known bug fixes are listed as expected differences.

### Rules for every stage

- `scrydex/` and `endpoint/` are not changed.
- Tests are offline. `scrydex/tests/integration` is never run.
- Every workaround carries a `GAP-NN` comment and stays in one place.
- Endpoint bugs are reproduced, then filed as `unverified` with `issues.py add`.
- Tests are not weakened to pass.
- No commit, push or merge unless you ask.

### Most likely to go wrong

| Case | Expected | Stage |
|---|---|---|
| A caller stops a walk half way | Bought pages stay stored; no coverage row | 4 |
| The collection grows during a walk | It ends, with no false "complete" | 4 |
| Two tasks read or write at once | No lost rows, no locked database | 3, 4 |
| Cancelled between response and save | Never a half-written page | 4 |
| A delivery repeats, or arrives with two signatures | Handled once; either valid signature is accepted | 8 |

### Choices made while building

- **Slashes around an ID are kept.** The old SDK strips them, so `/me1-1/` found the card. Here it is another ID, sent encoded.
- **An event marks its game's rows whichever client receives it.** The old SDK ignores games the client does not serve, although the rows can share a file.
- **A malformed `Content-Length` is answered 400.** A missing one is still 411.
- **A sync stores without validating.** The old one stops at the first record the models reject. Reading that record is what reports it now.
- **Tasks that want the same answer buy it once.** The others wait for it. Cancelling one does not end the request, unless nobody is left who wants it.
- **A sync buys for itself, and reads that come meanwhile wait for it.** Syncs with a `max_age` that run at once buy once, and all but one return 0.
- **A delivery is answered once its rows are marked stale.** If that fails the answer is 500, so Scrydex delivers it again. A repeat that arrives meanwhile gets 503.
- **`start()` opens the port before `on_ready` runs**, and closes the client if no secret is configured. A signature with two timestamps is refused. `scrydex.events.PAYLOAD_FREE_EVENTS`, never exported, is gone.
- **The database runs in WAL mode**, so a client that reads does not block another that writes. SQLite's refusals are raised as `StorageError`.
- **Known limit, as before:** if one record leaves a collection and another joins it between two pages, the total is unchanged and a record can be missed.
- **An image over 32 MiB is refused.** The old SDK has no limit.
- **An image URL may not name another port or a login**, and neither may a redirect. The timeout covers the whole image, not each read. Tasks that want one image download it once. A transport given to `ImageClient` stays open, and the caller closes it.
- **`Migration` is no longer exported.** There is one schema and nothing to migrate. Decided by the owner on 2026-12-26.
- **Also different, found in review:** a coverage date is that of its oldest page, not its last. A sync counts distinct rows held, not every record read, and skips a record without an ID. Listing order can be given as text, and an unknown one raises `ValueError`. `client.images` raises `LibraryError` after `close`. A lost image connection raises `ConnectionFailedError`, not an `httpx` error. `:`, `\`, a trailing dot or space, and unprintable characters are refused in image URLs on every system.
- **`transport=` is a new keyword on the clients**, for tests. The images use it too, so a client with a mock never contacts the real image host.
- **A failure is shared like an answer.** Everyone waiting for one request gets its failure, and nobody sends it again. A refusal by the plan is each task's own.
- **A walk that finds a collection not to be whole ends that it counts as held.** The next read buys what is missing. A slow, older reading never replaces a later one.
- **Marks of stale data are in the file**, in `scrydex_marks`, so a client that takes the events and another that buys the cards agree.
- **An ID that is not text cannot be a row.** SQLite would turn a number into text, and no read would find it.
- **`limit` and `n` must be whole numbers.** Anything else raises `TypeError` before a request.
- **A single record that a sync paid for and cannot store raises.** The old SDK returns 1.

### Decided by the owner on 2026-12-26

1. `Migration` is dropped from the exports.
2. `max_age` spares a sync by age alone, also after an event has marked prices stale. It is the caller's limit on spending. A price handler that wants fresh rows leaves it out, and the docs say so.
3. An image whose cache write fails is still returned, with a warning in the log. `download` raises if the caller's own file cannot be written.
4. A collection with a record that cannot be a row counts as recently read, in `scrydex_reads`, so `max_age` spares it. It never counts as held whole, so no search calls itself complete on it.
5. Image names that differ only by letter case, or by a Windows short name, never share a cached file.

## 5. Unimplemented design notes

None is included unless you say so.

| Note | What it changes | My suggestion |
|---|---|---|
| `directory-restructure` | New package tree | **Include.** Section 2 follows its direction |
| `migration-baseline` | One initial schema, forward only, `auto_migrate`, public `migrate()`, backup first | **Include the single schema** (see question 4); defer the rest |
| `specific-errors` | A separate class for each kind of failure | **Include for new cases only**, such as a lost connection |
| `search-typing` | `SearchTerm[T]` and a query class per resource | Defer. It changes the public search API and has open questions |
| `logging-events` | Log events that can be switched on and off | Defer. No design yet |
| `naming-visability` | Naming sweep; phase 1 of 10 is done | Apply its rules to new code; do not run the sweep |
| `new-readme` | New README | Do in stage 10 |
| `scrydex-integrity` | A separate project | Out of scope |
| Described in docs, never built: credit budgets and `usage_report()`, price history, Vision client, `orderBy`, `select`, `page_size`, OR and NOT across fields | New features | Defer all |

## 6. The live API docs differ from the SDK

Read on 2026-12-25 from the public documentation, through a page-reading agent. No API call was made.

| Topic | Live docs | Current SDK |
|---|---|---|
| Plan limits | The pricing page lists graded prices, population reports, price history and Vision for **all** plans. Styling such as greyed text would not have been visible to me | Refuses everything but raw prices on Starter |
| Riftbound sealed products | Search, single and per expansion | Raises `UnsupportedResourceError` |
| Page size | One Piece and Riftbound cards allow 250 | Always 100, so up to 2.5 times the credits |
| Listings | Filters such as `days`, `source`, `grade`; no `orderBy` | Sends an unconfirmed `orderBy` and no filters |
| Collections marked "unconfirmed" in our docs | `sealed`, `expansions/{id}/sealed` and `cards/{id}/listings` are documented | Already implemented |
| Expansion cards for Lorcana and Gundam | Not listed | Implemented, unconfirmed |
| Envelope | Most examples show `pageSize`, `totalCount` | Reads `page_size`, `total_count`, as in a real response from November |

## 7. Questions for you

Each has a default that I will use if you approve the plan without comment.

1. **Import name.** Should the rewrite import as `scrydex`, in its own environment, or as `scrydex_rewrite`? *Default: `scrydex`.* The existing tests can then be ported almost unchanged. The two cannot be installed together.
2. **Public interface.** Keep it identical apart from bug fixes? *Default: yes.*
3. **Copying.** May I copy models, enums, params, config, query and SQL where they still fit? *Default: yes.* Everything that touches HTTP or fetching is written new.
4. **Database.** Start with one fresh schema in a **new default folder**, unable to open existing databases? *Default: yes.* Sharing the current default path could damage your stored data.
5. **Lost connections.** Raw `httpx` exceptions escape today, and Endpoint uses `httpx2`, so exact parity is impossible. Add a `ConnectionFailedError` under `APIError`? *Default: yes.*
6. **Plan limits.** Keep refusing Starter accounts, given section 6? *Default: keep, for parity.* Checking the page yourself, or one call from a Starter account, would settle it.
7. **API additions.** Include Riftbound sealed products and the 250 page size? *Default: no; list them as follow-ups.*
8. **Bugs.** Fix all 11 in [scrydex-bugs.md](scrydex-bugs.md) in the rewrite? *Default: yes.* Fixing the first one means stale reads spend a credit where today they silently spend none.
9. **Packages.** May I create `scrydex-rewrite/.venv` and install `httpx2`, `pydantic`, `aiosqlite` and the test tools there? *Default: yes.*
10. **Models.** Are the models in section 4 approved, with a separate Opus reviewer for each stage? This starts one agent per Sonnet stage and one reviewer per stage.
