# Cache

The API bills per request and its own documentation recommends caching
responses. The SDK does it unconditionally, in SQLite, in the per-user cache
directory — and the surface a caller manages it through is called
`client.storage`, not `client.cache`, because what it holds is data the
account paid for. "Cache" is the wrong word to read before deciding whether
something is safe to clear.

The database has two jobs, and they are not the same job:

1. Avoid paying for the same data twice.
2. Serve data locally to callers who want the dataset more than the API —
   which is `LocalScrydex`, a client with no key, no session and no way to
   spend a credit. See [clients.md](clients.md).

Both read the same file, in two shapes. A **response** is one HTTP body
keyed by the request that produced it, and it does the first job. An
**entity row** is one API record keyed by its own id, derived from those
bodies, and it does the second — a card that arrived inside a collection
page is addressable by that page's key alone without it, which is how a
seeded database came to hold tens of thousands of paid-for cards and serve
none of them to a single-card lookup.

The second job is also why the stored unit is the raw response body rather
than a serialised model: see [models.md](models.md).

## Expiry

Expiry is **two configuration values and not a property of the data**. There
is no `CacheTier`, no `tier` declaration on a resource and no
`tier_overrides`; a tiered design was specified and what shipped is a TTL
per store.

| Option | Expires | Default |
|---|---|---|
| `storage.endpoint_ttl` | a stored response body | `None` — forever |
| `storage.entity_ttl` | a stored card, expansion, listing or product | `None` — forever |

Both take seconds, an ISO 8601 duration such as `"PT1H"`, or a `timedelta`.
`0` and `None` both mean forever, stored as `None`, and the repositories
filter on an age in seconds, so `Namespace` is where forever becomes
`math.inf`. Forever is the default because it is what keeps a filled
database free: a stored response is never
re-requested, and so never costs a second credit.

A card does not change. A price changes. Both arrive in the same payload but
are stored apart — see [the two halves that
move](#the-two-halves-that-move) — and there is still one TTL over the two,
so an account that follows prices sets `storage.entity_ttl` or calls
`sync_cards` at the call site rather than expecting the SDK to know which
half of a card went stale.

"No expiry" is not "immutable". Every resource has a `sync_` call that
buys it again, and each takes a `max_age` so a scheduled one does not re-buy
what it bought an hour ago — see [resources.md](resources.md). Anything
stored can be removed through the management surface below. It simply is not
expired on a timer.

An expired row is a **miss, not an error**: `fresh_filter` narrows every
entity read by the TTL, so a row past it reads as absent and the caller pays
once to fill it in. On `LocalScrydex` there is nothing to pay, so a response
past its TTL is a response that no longer answers at all.

## Storage

SQLite, one database file, through `aiosqlite`. `db_path` names that
**file**, not a directory containing it, and when it is left out the file is
`scrydex.db` inside the per-user cache directory.

| OS | Default location |
|---|---|
| Windows | `%LOCALAPPDATA%\Cache\scrydex-python\scrydex.db` |
| Linux | `$XDG_CACHE_HOME/scrydex-python/scrydex.db`, or `~/.cache/scrydex-python/` |
| macOS | `~/Library/Caches/scrydex-python/scrydex.db` |

`default_cache_dir` computes those from `Path.home()` and two environment
variables, and `platformdirs` is **not** a dependency — it was dropped on
2026-11-23. The Windows layout is the SDK's own and deliberately not
platformdirs' `%LOCALAPPDATA%\<app>\Cache`: it is where every database
written so far already is, and matching platformdirs would have moved the
default file and left that data behind.

```python
from scrydex import Scrydex, ScrydexConfig

# Default: the OS cache directory, created if it is not there.
client = Scrydex()

# The same default, said out loud. `null` in a JSON config does this too.
client = Scrydex(ScrydexConfig(storage={"db_path": None}))

# A workspace dataset. The parent directory must already exist.
client = Scrydex(ScrydexConfig(storage={"db_path": "./data/scrydex.db"}))

# Nothing written to disk: an in-memory database that dies with the client.
client = Scrydex(ScrydexConfig(storage={"enabled": False}))
```

`storage.enabled=False` is the one switch that turns storage off, and
`db_path` only says *where* the file goes — a `None` there is the default
folder, not an off switch.

Off does not change a method signature or add a branch. The runtime opens a
`:memory:` database instead of a file, so every write below that line is
still unconditional, nothing reaches disk, and the first `get_` of anything
is a request because an empty table answers nothing. The one thing that does
change is a call whose whole purpose is the database -- a `sync_`, a
`refresh_`, a `discover_` -- which raises
[`StorageRequiredError`](errors.md) rather than filling rows nothing will
read.

Requirements, and what holds each:

- The database is never written inside the installed package. An SDK that
  writes to its own `site-packages` breaks on reinstall and on read-only
  installs.
- The SDK creates the file, applies the schema and owns the connection. The
  caller supplies a path at most. The default directory is created; a path
  the caller typed is not, and its parent missing is a `ValueError` from
  `ScrydexConfig` rather than a directory invented on their behalf.
- **The connection opens on first use, not in `__init__`**, because opening
  an aiosqlite connection is an `await` and a client is built synchronously.
  `_conn` is published only once the schema and metadata are in place, under
  a lock, so a second caller is either held there or handed a database fit
  to query — and a run served entirely from the API never opens one at all.
- Every table the SDK owns is named `scrydex_*` — `scrydex_responses`,
  `scrydex_metadata`, `scrydex_coverage`, and
  `scrydex_<package>_<entity>` per game — so a caller-supplied path
  pointing at a database another application already uses cannot collide
  with its tables. `tests/test_schema.py` pins the emitted DDL as literals.
- Every table is `STRICT`, and every JSON column carries
  `CHECK (json_valid(...))`.
- Writes are serialised rather than assumed safe. One connection is one
  implicit SQLite transaction, so `transaction()` blocks take a lock:
  two overlapping blocks would otherwise share it, and whichever left first
  would commit the other's half-written work.
- **The schema generation lives in `PRAGMA user_version`**, and the SDK's
  own versions live in `scrydex_metadata` — `sdk_version`, `api_version`
  and a mirrored `schema_version`, in a single enforced row. The pragma is
  an integer in the file header, which makes it the only ledger a migration
  can both read before any table exists and roll back with the transaction
  that wrote it. The mirrored column is kept because a release older than
  v5 reads that row and nothing else to tell that a newer one wrote the
  file. An `api_version` change discards `scrydex_responses` with a
  `WARNING` naming how many rows went, because bodies from another API
  version may not match the new shape. An `sdk_version` change discards
  nothing.

### Migrations are a ledger, not a sniff

`CREATE TABLE IF NOT EXISTS` leaves an existing table alone, so a schema
change the SDK makes to a table someone's database already holds has to be
applied by hand. `PRAGMA user_version` is what records which of those
changes a file has had: `storage/migrations/` holds them as an ordered
list — one module per change under `steps/`, each with the generation it
brings a file up to — and a file already stamped at `SCHEMA_VERSION` runs
none of them. Before the ledger existed they were four methods that sniffed
`PRAGMA table_info` on *every* connection open — fourteen queries, forever,
on a database that had been current for months.

- **One transaction per step, with the stamp inside it.** `upgrade()` opens
  `BEGIN IMMEDIATE`, runs the step, sets `user_version` to that step's
  generation and commits. A step that raises or crashes partway rolls back
  completely, so the file is left at the last step that finished and never
  between two. This is the one thing the single module could not promise:
  Python's `sqlite3` opens a transaction of its own only before `INSERT`,
  `UPDATE`, `DELETE` and `REPLACE`, so a bare `ALTER` or `DROP` committed
  on the spot — a step that died after adding one of three columns left
  the file half-changed while it still read as the old generation.
- **The ledger is a header integer because the stamp has to roll back with
  the step.** A row in `scrydex_metadata` can only be written once the
  schema load has created that table, which is one commit too late to
  belong to the step it records. That is the whole reason the authority
  moved out of the row the SDK still mirrors into.
- **`IMMEDIATE` is what makes two processes safe.** It takes the write lock
  at `BEGIN`, so the second process to open a file waits, re-reads the
  version inside its own transaction, and skips whatever the first already
  ran.
- **Every step runs before the schema load**, so each one sees the file's
  real old shape rather than one `CREATE TABLE IF NOT EXISTS` has papered
  over. There is no `before_schema` flag and no second phase, so there is
  one order to reason about instead of two: a step allows for a table that
  is not there at all (a new file has none) and skips when there is nothing
  to change, and a step that fills a table the schema adds creates that
  table itself.
- **One file per schema change**, in `steps/`, named `vNNN_<what_it_does>`
  — with a letter first, because a Python module name cannot start with a
  digit, and zero-padded so the folder lists in order past nine steps.
  `registry.py` lists them by hand rather than discovering them from the
  folder, so a frozen or zipped install finds the same steps as a source
  checkout, and it raises at import time on a gap or a repeat.
- **Everything that stops an upgrade raises `StorageMigrationError`**: a
  file from a newer release, a step that refuses on purpose, a step that
  crashes. It carries `at`, `target` and `step`, chains whatever the step
  raised as `__cause__`, and subclasses `StorageError`, so code written to
  catch the old module's refusals goes on working. Cancellation and
  `KeyboardInterrupt` are rolled back but not wrapped, so an `asyncio`
  cancel still means a cancel.
- **A file from a newer release is refused** before anything is read or
  changed, with both generations named and `step` left `None`. This release
  does not know what that one changed.
- **An existing database moves onto the new ledger on its first open.** A
  file written before v5 has a `user_version` of 0, so it runs every step
  once more; all of them check the file before changing anything, so on an
  up-to-date file they change nothing and it is stamped current. A step
  that was ever conditional on something other than the shape it repairs
  would not have that property.
- **A step may drop what it superseded**, which a step that runs on every
  open never could.
- **A schema the SDK cannot use is refused, never silently dropped.** A
  database from before entity payloads became JSON would survive the schema
  load and fail later on an insert with a message about a missing column and
  nothing about why. `v001_reject_pre_json_entities` raises a `StorageError`
  that names the table and the repair; it drops nothing, because that is a
  decision about someone's data and not one a constructor makes.
- **A column the SDK gained is added in place.**
  `v004_add_cards_includes_columns` gives an existing cards table the three
  `includes_*` columns, defaulting to 0 — which is the truth about those
  rows: they were fetched before the SDK asked for the fields. A `get`
  wanting one reads past such a row and pays once.
- **`scrydex_coverage` is the one table dropped rather than refused.** Its
  key changed shape, which no `ALTER TABLE` reaches, and
  `v002_drop_pre_expansion_coverage` takes a table that still has a `scope`
  column. It is the only table that can be dropped safely, because a
  coverage row is bookkeeping *about* the data and not the data: the page
  bodies it was derived from are still stored, so the next sweep of a scope
  replays them for no credit and writes the row again.
- **The two response indexes were renamed**, from `scydex_` to `scrydex_`,
  by `v005_drop_misspelled_response_indexes`: an index holds nothing and
  the schema load rebuilds it in the same open.
- **The mirrored column is itself a migration.**
  `v006_add_metadata_schema_version` adds `schema_version` to a metadata
  table written before that column existed. It is the one column `schema/`
  cannot deliver to a table `CREATE TABLE IF NOT EXISTS` leaves alone, and
  the one the stamp older releases read is written to.
- **There are still no down-migrations.** The entity tables are derived
  from the stored bodies, so the recovery path for a bad migration is
  `StorageManager.reindex`, which costs no credits.

### Why SQLite

The draft `JSONCache` wrote one file per record. That cannot do atomic
concurrent writes, expiry as a query, or the bulk scans the enum-discovery
workflow in [models.md](models.md) depends on. SQLite is in the standard
library, so the schema costs nothing; `aiosqlite` is the thin async wrapper
over it and one of the SDK's three runtime dependencies — see
[distribution.md](distribution.md).

## Responses

A response row is the raw body plus what the SDK needs to find it again.
`scrydex_responses`:

| Column | Purpose |
|---|---|
| `request_key` | The canonical request — path, then sorted query parameters |
| `path` | The path alone, such as `/pokemon/v1/cards` |
| `params` | The canonical query string |
| `api_version` | The API version that served it |
| `body` | The unmodified response body, as text |
| `fetched_at` | When the request was made |

There is no `tier` and no `expires_at` column, and no version column
either. Expiry is `storage.endpoint_ttl` compared against `fetched_at` at
read time; the SDK and API versions are in the one `scrydex_metadata` row,
and the schema generation is in `PRAGMA user_version`, mirrored into that
same row.

The key is built by `request_key(path, params)`: the path, then
`urlencode(sorted(params))`. Sorted, because two spellings of the same
request must not become two rows and two credits; `urlencode`d, because an
`&` inside a parameter value would otherwise forge a second parameter and
collide two different requests onto one key — one of them then being served
a body the other paid for.

The **API version is a segment of the path**, between the game and the
resource: `/pokemon/v1/cards/base1-4`. `Namespace._url` builds it from the
namespace's `api_version`, so two API versions of one resource cannot collide
on a key.

The body is stored **before validation and in its own transaction**, so a
response no model can parse is still a response the account owns. This is
load-bearing for [model failure handling](models.md). The transport hands
over the raw text, so the stored unit is byte-identical to what was served.

Collection responses are stored per page, keyed by their `page` and
`page_size`. A page and the records inside it are separate rows — a page is
a paid-for response and comes back as it was served, never reconstructed
from its parts — and the page write also derives an entity row per record it
carried, so those records *are* reachable on their own.

An expired response is a miss, and it stays on disk until it is overwritten,
pruned or cleared. There is no sweeper and no eviction policy; the one size
bound is `max_response_bytes`, and it is off by default.

## Entity rows

One row per API record, keyed by the record's own id, derived from the
response bodies and never written from anywhere else.

```text
scrydex_responses                authoritative, request-keyed
    │  (derived on every write, in a second transaction)
    ▼
scrydex_pokemon_cards            id, expansion_id, sort order, data, includes_*
scrydex_pokemon_pop_reports      card_id, variant, data
scrydex_pokemon_prices           card_id, variant, kind, data
scrydex_pokemon_expansions       id, data
scrydex_pokemon_products         id, expansion_id, data      (sealed games)
scrydex_one_piece_products       id, expansion_id, data      (sealed games)
scrydex_pokemon_listings         id, data                    (Pokémon only)
```

**A table exists where a model exists.** `scrydex_pokemon_cards` and never
`scrydex_cards`, for the reason [models.md](models.md) gives for there being
no shared card parent: the games are independent schemas that happen to
overlap, and a shared table makes every divergence either a breaking change
for every game or a column that is nullable everywhere to stay true
somewhere.

**The whole payload goes in `data`, as JSON.** A scalar column is promoted
only where a query already orders or filters on one, which is
`expansion_id` and `expansion_sort_order` on cards and `expansion_id` on
products, and nothing else. That is what makes the projection
drift-tolerant: a field the API adds is stored anyway and lost by nothing,
until somebody wants to filter on it.

The shape is declared in **SQL and rendered once per game**, not on the
model. `schema/entities.sql` carries `{prefix}`, which
`ScrydexStorage._init_schema` replaces with `scrydex_<package>` for every
`TCG` — so a column added to the card shape is one edit rather than six.
There is no `__table__`, `__key__`, `__columns__`, `__references__` or
`__indexes__` on any model; that was a design, and this is what was built.

The three `includes_*` columns are the one piece of bookkeeping the payload
cannot supply. They record what `data` **holds**, not what was asked for:
every card request asks for every `include`, because they are free, so a `0`
is the API declining to serve the field. `includes_filter` narrows a read by
them, which is what makes a `pop_reports=True` lookup pass over a row
written before the SDK asked and pay once to fill it in.

No foreign keys, and nothing has to be written in a particular order. A card
carries its whole expansion, so `upsert_card` writes the expansion row along
with it — free, and on a game whose API serves no expansion collection, the
only way an expansion is ever stored. The expansion also stays inline in the
card's own `data`, so there is one validation path and one model whichever
route found the record.

### The two halves that move

**A card does not change and a price does**, and the one thing lifted out of
`data` is the half that does. `{prefix}_pop_reports` and `{prefix}_prices`
hold it; `{prefix}_cards.data` is the card as the API served it with those
two keys emptied out.

Both arrive inside the card payload, per variant, so the key is the variant
rather than the card. Prices split again by `kind` — the payload's `type` —
because a card may carry raw prices and no graded ones on any plan, which is
already why `includes_raw_prices` and `includes_graded_prices` are separate
columns. There is no `CHECK` on `kind`: a third kind the API grows is stored
rather than made to reject the card that carried it, the same bargain `data`
makes with a field the SDK has never heard of.

`split` takes them out on the way in and `inline` puts them back on the way
out, so a caller still gets one whole card from one model — the three card
reads carry them as two correlated subqueries on a primary-key prefix, and a
card is still one row of results. Two things make that safe:

- **Emptied, not removed.** Five of the six variant models require `prices`,
  so a stored payload has to validate on its own even with nothing to put
  back.
- **A card with no rows in either table is served untouched.** That is both
  a card the API served no prices for — whose `data` already says `[]` — and
  a row written before the split, whose `data` still holds both inline. A
  `reindex()` moves the second across for no credit; until then it answers
  with what it was stored with rather than with nothing.

The rows are replaced rather than upserted over, because the payload decides
which variants there are: a card that lost one would otherwise keep the row
of the last payload that had it. The delete and the inserts run inside the
caller's transaction, with the card row they came from.

What this is for: prices and graded counts are readable on their own, by
`get_prices(card_id, kind=...)` and `get_pop_reports(card_id)`, without
building the card around them — and a card page's stored bytes are no longer
duplicated by a card row that repeats the whole market inside it.

`includes_*` is unchanged and still what a read filters on. It records what
the API served, which a row count cannot: a card nobody has graded carries
`pop_reports: []` and no row, and only the bit tells that apart from a plan
that does not serve the field at all.

`kind` is read back descending, so raw precedes graded. Position carries no
meaning in either model — every price names its own `type`, `condition` and
`grade` — so that is the API's usual order restored rather than a guarantee.

Rules:

- **Bodies are authoritative and entity rows are derived.** Nothing writes
  an entity row from any other source, so a card's bytes exist twice but
  only one of the two is ever authored.
- `reindex()` rebuilds the rows from `scrydex_responses` alone, for **no
  credit**. It is the repair, and it is how a database seeded before a
  column existed gains it without paying again.
- A page is never reconstructed from entity rows. The page row answers a
  page lookup, because a page is a response that was paid for.
- **Storage imports no game namespace.** The write path needs a table prefix and no
  model, which is what lets `StorageManager` rebuild rows for all six
  games without importing one — cards, expansions and products alike.
  Listings are the exception and are read and written by Pokemon's own
  repository, so a body of theirs is neither pruned nor reindexed —
  nothing storage can reach could rebuild it.

The cost is the duplication: a card page's bytes sit beside the hundred card
rows derived from them. That was chosen deliberately and is what `prune`
below reclaims.

## Coverage

A local answer that cannot say whether it is the whole answer is a machine
for producing confidently incomplete results. `scrydex_coverage` holds one
row per **game, resource and expansion**, and `expansion_id` is `''` for a
collection that spans the game — so `/pokemon/v1/cards` and
`/pokemon/v1/expansions/base1/cards` are the same key shape with and without
a set.

| Column | Purpose |
|---|---|
| `tcg` | The game's path segment, `pokemon` |
| `resource` | `cards`, `expansions` or `sealed` |
| `expansion_id` | The set, or `''` for the whole game |
| `record_count` | How many records the API says it holds |
| `synced_at` | When that count was read |
| `has_raw_prices`, `has_graded_prices`, `has_pop_reports` | What the plan served the sweep |

It was keyed by a collection's request path until the key was decomposed
into these columns, and two things came of that:

1. **A caller holding an expansion ID can ask about it directly**, which is
   what a stored query filtered on `expansion.id` needs — it asks three
   expansions whether they are held rather than reassembling three paths.
2. **The cards and the sealed products of one expansion are separate
   rows.** They were the same row before `resource` was part of the key,
   and each sweep made the other's claim wrong: one collection vouching
   for a size it did not hold, the other re-fetched for ever.

**Completeness is still derived, not stored.**
`CoverageRepository.is_complete` counts the rows actually held and compares
them against `record_count`. A stored flag could disagree with the tables
it describes; a comparison cannot. There is no `complete` / `partial` /
`unknown` / `stale` state column, and no `pages_seen` — a scope with no row
is simply not known to be whole, which is what sends a caller to the API.

**The three feature flags are the one exception, and they have to be.** A
card nobody has graded carries no graded prices on any plan, so counting the
rows that carry them can never reach the collection's size and a
`graded_prices=True` read would re-sweep for ever — hundreds of credits on a
catalogue, every call. The flag answers the question a row count cannot:
what the *plan* served when the sweep ran. Every request carries every
``include``, so that is the account's plan rather than what the caller asked
for, which is also what stops a catalogue swept plainly from being swept
again the first time someone asks it for prices. A sweep answered entirely
from stored bodies may never have read the plan, and falls back to what the
caller asked for — understated, never overstated, and the flags accumulate
rather than replace, so the understatement costs one later sweep and never a
loop.

Two rules make the whole thing load-bearing rather than decorative:

1. **A sweep writes the row only when it held everything.** A walk cut
   short by `limit` left pages unbought, so it writes nothing and leaves its
   rows behind without leaving them passing for the whole. A table filled by
   card sweeps alone does not answer for the expansion collection either,
   because rows arriving that way carry no coverage row.
2. **Only `mark_stale` takes a claim away.** A webhook says which
   expansions changed, so `CoverageRepository.mark_stale` clears the named
   feature's flag on those expansions and on every game-wide collection
   that holds their cards. It is the collection half of what
   `CardsResource.mark_stale` does to the rows, and `BaseClient._mark_stale`
   does both: the bits are what a single-card read filters on, the flags are
   what a collection read asks instead of counting rows, and clearing one
   alone leaves the other serving what the event just said is wrong. The
   counts stay, because what moved was a price and not the size of a set.

`LocalScrydex` is the exception, and it is one line: `is_complete` returns
`True` unconditionally. That database is the whole world — nothing can be
swept into it — so every collection it holds is as complete as it will ever
be, however little that is.

Listings have no coverage row and read none. A coverage row says "the API
holds `n` of these and the database holds all of them", and no listing
collection can ever satisfy it: it grows with every sale. A listing snapshot
carries its own `updated_at` instead, which is a claim about the whole row
because the whole row was bought at once — see
[resources.md](resources.md#listings-are-not-synced).

## Management

The surface is `client.storage`, and it is named `storage` and not `cache`
because what it holds is data the account paid for. Built in
[003](../proposals/v4/complete/003-bound-the-database-and-give-it-an-api.md),
which also measured why it had to exist: 1.318 GB, 548 MB of it page bodies
duplicating the card rows stored beside them, and no way to shrink it but
deleting the file.

```python
info   = await client.storage.stats()        # path, file size, rows and bytes per table
held   = await client.storage.coverage()     # one Coverage per swept collection
report = await client.storage.prune(dry_run=True)   # what a prune would take
report = await client.storage.prune()       # the replayable page bodies
rows   = await client.storage.reindex()     # entity rows from the bodies, free
rows   = await client.storage.clear(tcg="pokemon")     # both stores, destructive
bytes  = await client.storage.vacuum()      # hand the freed pages back to the disk
```

Every operation is explicit. Nothing in the SDK deletes a row on its own,
with one configured exception: `max_response_bytes` applies `prune` when a
connection opens, and it is `None` — off — unless it is set.

**`prune` is safe because entity rows are derived.** A page body whose every
record is already a row in its game's table carries nothing the database
does not hold twice, and that is checked rather than assumed: the predicate
is counted in SQL against the table the body's path routes to, and a body
one record short is left alone whatever the cap says. What a prune costs is
a later sweep of that scope paying for the page again, because the body it
would have replayed for free is gone — and with it, what `reindex` would
have rebuilt from.

`prune(responses="all")` adds the single-record bodies, and is documented as
the destructive option because a record body is the only copy of that record
as the API served it. On the measured database it bought 6 rows and 14,849
bytes against the default's 1,681 rows and 545.8 MB, so it is offered and
not recommended.

**Both read the response table as a stream.** The whole table is the point
of either call, so neither holds it in memory first: `ResponseRepository
.stored()` is an async iterator, and `prune` closes it explicitly
(`contextlib.aclosing`) because a `max_bytes` cap leaves the loop by
`break` and the delete that follows writes to the table that cursor is
scanning. `reindex` asks the same listing to carry the bodies along, so it
reads each one in the pass that found it rather than by a second lookup per
row, and commits every 200 responses rather than once each — an interrupted
rebuild therefore loses at most one batch, which the next `reindex` writes
again for no credit.

**`prune` asks its predicate of a window, not a row.** The listing is
batched 500 rows at a time and each batch is grouped by the table its
bodies route to, so one statement answers for up to 500 responses where
there was one per response: 2,271 statements became 18 on the 1.69 GB
database, and 17.6 s became 13.1 s. What remains is SQLite's own JSON
work, which no batching moves. **The routing stays in Python**
deliberately — a `path LIKE` in SQL would be a second copy of the
decision about which table a body is proved against, free to be looser
than the first, and a looser predicate is what deletes a body nothing
can replay. Batching changed which statement asks and nothing about
what is asked, which is why the two predicates were held to the same
key sets *in the same order* over a real database before the new one
replaced the old.

`vacuum` is never implicit. SQLite does not hand freed pages back to the
filesystem, so a pruned file stays the size of its high-water mark until it
runs — and it rewrites the whole file, wanting free disk space to match.
Measured on the 1.318 GB database: `prune` took 13.2 s and changed the file
size not at all; `vacuum` then took 53.7 s and left 762.8 MB, with all
107,102 MTG card rows and 24 complete scopes intact.

## Configuration

One section reaches this layer, `StorageConfig`, and all five of its
options are documented in [config.md](config.md#options):

| Option | Default | Effect |
|---|---|---|
| `storage.enabled` | `True` | Whether anything is written to disk; `False` is an in-memory database |
| `storage.db_path` | `None` — `scrydex.db` in the OS cache directory | Where the database file goes |
| `storage.endpoint_ttl` | `None` — forever | When a stored body stops answering |
| `storage.entity_ttl` | `None` — forever | When a stored entity row stops answering |
| `storage.max_response_bytes` | `None` — no cap | Prune replayable bodies when a connection opens |

There is no `cache` option, no `CacheConfig`, no `short_ttl` and no
`tier_overrides`. Storage is not optional and expiry is not tiered; the two
TTLs above are the whole of it.

`max_response_bytes` is the only thing in the SDK that deletes a row the
caller did not ask it to, which is why it is off by default: an SDK whose
point is not paying twice should not delete what the account bought. Set it
and the first connection a client opens prunes the oldest *replayable*
bodies until the rest fit — oldest first, because the newest body is the one
a resumed sweep is about to replay. The file can therefore stay over the cap,
and nothing paid for is lost. `prune(dry_run=True)` first, on a database that
matters.

`LocalScrydex` passes no cap at all. The cap deletes bodies on the
understanding that a later sweep can buy them back, and that client cannot
buy anything; `prune` is still reachable on it as the caller's own decision.

## The database outlives the subscription

An account that stops buying card data still owns what it bought, and
`LocalScrydex` is the client that reads it — same games, same calls, same
tables, no key and no session. A lookup it cannot answer raises rather than
asking the API: `NotFoundError` for a record the database does not hold, and
`LocalOnlyError` for anything only the API could have provided.

That is the whole of the dataset story. There is no export layer and no
`scrydex.export` module: a caller who wants portable files has
`client.storage` to read the database and a `json.dumps` to write them,
which is less code than an export configuration would be.
