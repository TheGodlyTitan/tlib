# scrydex.py

An unofficial, asynchronous Python SDK for the [Scrydex API](https://scrydex.com).
Validated Pydantic models, six card games, and a local SQLite database that
keeps every response the account has paid for so the same lookup is never
bought twice.

> **Disclaimer:** independently developed and unofficial. Not affiliated with,
> endorsed by, or maintained by Scrydex.

```bash
pip install scrydex.py
```

```python
import asyncio
from scrydex import Scrydex

async def main():
    async with Scrydex() as client:
        card = await client.pokemon.get_card("base1-4")
        print(card.name, card.rarity, card.expansion.name)

asyncio.run(main())
```

The import is `scrydex`; the distribution is `scrydex.py`. **Python 3.12 or
newer.** Three runtime dependencies: `httpx`, `pydantic`, `aiosqlite`.

## What it is

| | |
|---|---|
| **Six games** | Pokémon, Magic: The Gathering, Lorcana, One Piece, Gundam, Riftbound |
| **Async** | `httpx` underneath, one transport per client |
| **Typed** | Pydantic v2 models, a game's own enums, a `py.typed` marker |
| **Stored** | SQLite, on by default, persistent across restarts |
| **Plan-aware** | The plan is derived at startup and gates what is asked for |
| **Webhooks** | Price and population events, verified and dispatched by handler name |

Not in this release: search and query parameters (`q`, `orderBy`, `select`),
price history, the Vision client, and local credit budgeting.

## Credentials

Two values, from your Scrydex dashboard. Highest precedence first:

```python
from scrydex import Scrydex, ScrydexConfig

Scrydex(ScrydexConfig(api_key="...", team_id="..."))   # the constructor
```

```bash
export SCRYDEX_API_KEY=...                             # the environment
export SCRYDEX_TEAM_ID=...
```

A `.env` file in the working directory is read as a last resort, without a
dependency. Nothing is written back to `os.environ`, and neither value
appears in a log, a message or an exception.

`ScrydexConfig` is the only thing a client is constructed from —
`Scrydex()` with no argument builds one from the environment. Settings can
also come from a mapping or a JSON file, neither of which should ever carry
the two credentials:

```python
config = ScrydexConfig.from_json("scrydex.json", http={"timeout": 30})
```

## Clients

| Client | Serves |
|---|---|
| `Scrydex` | all six games behind one config, session and database |
| `PokemonClient`, `MTGClient`, `LorcanaClient`, `OnePieceClient`, `GundamClient`, `RiftboundClient` | one game, standalone |
| `LocalScrydex` | the local database only — no API key, no request, no credit |

A game namespace and its standalone client answer the same calls:
`Scrydex().pokemon` and `PokemonClient()` are the same `PokemonNamespace`,
and the difference is how many games share the one connection.

```python
from scrydex.pokemon import PokemonClient, PokemonCard, Rarity

async with PokemonClient() as client:
    card = await client.get_card("base1-4")
```

Entering the context manager reads the account's usage endpoint, which costs
no credit and is what proves the key and the team ID before anything
billable is sent.

## Retrieving

Every game serves cards and expansions:

```python
card  = await client.pokemon.get_card("base1-4")
cards = await client.pokemon.get_expansion_cards("base1")
exp   = await client.pokemon.get_expansion("base1")

async for card in client.pokemon.get_all_cards(limit=500):
    ...

async for exp in client.pokemon.get_all_expansions():
    ...
```

Bringing the local copy up to date is a `sync_`, one per resource and
scoped by an optional ID:

```python
await client.pokemon.sync_cards(card_id="base1-4")
await client.pokemon.sync_cards(expansion_id="base1")
await client.pokemon.sync_expansions()

result = await client.pokemon.sync_catalog(max_age=timedelta(days=1))
print(result.cards, result.expansions, result.products)
```

The API serves Pokemon's cards and expansions under a path per language, so
the three syncs above also take a `language=` — one language's catalogue is
a scope of its own, bought and tracked separately from the whole. Pokemon is
the only game it was ever observed for, and asking any other for one
raises `UnsupportedLanguageError` locally, before a credit is spent:

```python
from scrydex.pokemon import Language

result = await client.pokemon.sync_catalog(language=Language.JAPANESE)
```

## Searching

A search names the fields it filters by as keywords, against the
model of the thing it searches -- so a field the card does not carry is a
type error rather than a billed request:

```python
from scrydex.pokemon import Supertype
from scrydex.query import exact, startswith

async for card in client.pokemon.search_cards(
    name=startswith("Char"),
    supertype=Supertype.POKEMON,
    expansion={"id": exact("base1")},
):
    ...

cards = await client.pokemon.search_cards(name="Charizard").to_list()
card  = await client.pokemon.search_cards(name="Charizard").first()
```

Cards, expansions and sealed products are all searchable, through the same
engine: `search_cards` and `search_expansions` on every game,
`search_products` on Pokémon and One Piece.

Helpers for everything but a loose match — `exact`, `startswith`,
`contains`, `between`, `after`, `any_of`, `has_all`, `missing`, and the
rest — come from `scrydex.query`. A bare string matches *loosely*, which is
what a name search wants; `exact` is what an identifier wants.

`local` picks the source. `True` is the database, for no credits and only
over what is already stored; `False` is the API; and the default, `None`,
lets the SDK pick — it answers from the database only where the query means
the same thing both ways *and* a coverage row vouches for every expansion
it is confined to, and buys it otherwise.

```python
cards = await client.pokemon.search_cards(
    name="Charizard", local=True
).to_list()
```

A `LocalScrydex` searches that way whatever is passed. Local text matching
is SQLite's, so a hand-picked `local=True` is not identical to the API's —
which is why the result says where it came from.

Four things worth knowing:

- **A search costs one credit per page of matches**, and how many that is
  is not known until the first page is paid for. Pages are bought as they
  are pulled, so `limit=`, `break` and `first()` stop the spending.
- **The result says what it cost and where it came from.** `source`,
  `total_count`, `as_of` and `complete` on the `SearchResults`.
- **The matched cards are written to the database**, so an API search fills
  the local copy on its way past and a later `local=True` search over those
  rows is free.
- **A misspelled field raises `QueryError` before anything is sent.** The
  API ignores a parameter it cannot read and serves the page at full
  price, so the SDK refuses rather than letting one through. So do the
  forms it answers with an error — `any_of`, `none_of`, `|` and `~`
  against the API — because every refusal bills too.

Pokémon alone also serves listings and sealed products:

```python
product  = await client.pokemon.get_product(product_id)
products = await client.pokemon.get_expansion_products("base1")
await client.pokemon.sync_products(expansion_id="base1")
```

Listings are the one resource with no `sync_`. They come from sellers rather
than from a publisher's release schedule, so there is no bounded collection
to bring up to date — what is stored is a **snapshot** a caller asked for by
name: the top *n* listings of one card under one sort order, bought in one
go and replaced whole.

```python
from scrydex.pokemon import ListingSort

await client.pokemon.discover_listings(
    card_id="base1-4", sort=ListingSort.CHEAPEST, n=50
)

snapshot = await client.pokemon.get_listings("base1-4", ListingSort.CHEAPEST)
print(len(snapshot.data), snapshot.updated_at)   # free, reads the database

# Buy stored snapshots again, stalest first, under a hard cap.
await client.pokemon.refresh_listings(
    max_age=timedelta(minutes=30), max_snapshots=25
)
```

Rules worth knowing before the first run:

- **A credit is spent per request, not per result.** A page of 100 cards
  costs the same one credit as a single card, and `get_all_cards` over a
  catalogue of *n* cards costs `ceil(n / 100)` credits the first time it is
  walked. `limit` is what bounds that spend.
- **A stored answer is free.** `get_*` reads the database first and reaches
  the API only on a miss, and nothing it takes can be talked into spending.
  A `sync_*` is the call that buys, at one credit a request every time.
- **A failed request still bills.** 4xx included, which is why the plan is
  read before anything is sent rather than after.
- **The body is stored before any model sees it.** A payload the models
  reject is still a payload the account owns, and validating it again after
  the library catches up costs nothing.
- `pop_reports`, `raw_prices` and `graded_prices` say what a card must come
  back *carrying*, not what is asked of the API — every card request asks for
  all of them, because they are free.

## The local database

SQLite, one file, in the per-user cache directory for the operating system
(`%LOCALAPPDATA%\Cache\scrydex-python\scrydex.db` on Windows,
`~/.cache/scrydex-python/scrydex.db` on Linux,
`~/Library/Caches/scrydex-python/scrydex.db` on macOS). Point
`storage.db_path` at a file of your own, or pass `storage={"db_path":
None}` for a database that lives in memory and dies with the client.

Two stores, in one file. **Responses** are keyed by the request that bought
them and are authoritative. **Entity rows** — one per card, expansion,
listing or product — are derived from those bodies, which is what makes a
card that arrived inside a collection page addressable on its own.

The management surface is `client.storage`:

```python
info   = await client.storage.stats()               # size, rows and bytes per table
held   = await client.storage.coverage()            # what the API said each scope holds
report = await client.storage.prune(dry_run=True)   # what a prune would take
rows   = await client.storage.reindex()             # entity rows from the bodies, free
rows   = await client.storage.clear(tcg="pokemon")
freed  = await client.storage.vacuum()              # hand freed pages back to the disk
```

Nothing there runs on its own. `prune` is safe because entity rows are
derived: a page body whose every record is already a row beside it carries
nothing the file does not hold twice, and that is counted rather than
assumed. `max_response_bytes` is the one configured exception, applying a
prune when a connection opens, and it is off by default.

Data outlives the subscription. `LocalScrydex` reads the same tables with no
key, no session and no way to spend a credit:

```python
from scrydex import LocalScrydex

async with LocalScrydex() as client:
    card = await client.pokemon.get_card("base1-4")
```

It takes the same `ScrydexConfig` as `Scrydex`, and requires the other half
of it: a `storage.db_path` with a database behind it, and no credentials.

## Usage and plans

```python
usage = await client.usage()        # free, and never stored
usage.monthly_credits, usage.plan
```

The plan is derived from the account's monthly allowance at startup rather
than configured, and it gates what the SDK will ask for: a `pop_reports=True`
lookup on a plan that does not include them raises `PlanAccessError` before
the request is sent, so the credit is not spent. An allowance the SDK does
not recognise refuses to start — name the plan in `ScrydexConfig(plan=...)`
instead of letting a runtime that cannot gate serve a withheld field as an
empty one.

## Errors

Five bases, each naming the stratum that failed, so a narrow `except` never
has to read a message.

| Base | Raised by | Notable subclasses |
|---|---|---|
| `ConfigError` | configuration | — |
| `APIError` | the API | `NotFoundError`, `AuthenticationError`, `AuthorizationError`, `CreditCapError`, `ServerError`, `RateLimitError` |
| `StorageError` | the local database | — |
| `ModelError` | validation | `ModelValidationError` |
| `LibraryError` | the SDK itself | `PlanAccessError`, `UnknownPlanError`, `LocalOnlyError`, `UnsupportedLanguageError` |

All five descend from `ScrydexException`. `ModelValidationError` carries the
raw payload, and an unknown enum value is kept as its string with one warning
per distinct value rather than failing the response around it — one new
rarity never costs the caller the rest of the page.

## Configuration

| Option | Default | Effect |
|---|---|---|
| `api_key` | `SCRYDEX_API_KEY` | required by a client that reaches the API, ignored by `LocalScrydex` |
| `team_id` | `SCRYDEX_TEAM_ID` | the same |
| `plan` | derived from the allowance | skip or correct the derivation |
| `http.timeout` | `10.0` | seconds to wait for one request |
| `http.max_retries` | `3` | further attempts after a dropped connection, a read timeout or a `429` |
| `http.base_url` | `https://api.scrydex.com` | the API to send to |
| `storage.enabled` | `True` | whether anything is written to disk; `False` is an in-memory database |
| `storage.db_path` | `None` — `scrydex.db` in the OS cache directory | where the database file goes |
| `storage.endpoint_ttl` | `None` — forever | when a stored response stops answering |
| `storage.entity_ttl` | `None` — forever | when a stored card, expansion, listing or product stops answering |
| `storage.max_response_bytes` | `None` — no cap | prune replayable bodies on connect |
| `webhook` | `None` — off | the receiver's secret, host, port and path |

Everything optional lives in a section: `http`, `storage` or `webhook`.
A section left out is built with its defaults, except `webhook`, whose
absence turns webhooks off.

A `4xx` and a `5xx` are not retried: the first will fail the same way and
the second is the API failing on its own side, which the caller is better
placed to decide about than a loop inside a `get_`. A retry costs time and
never a credit — a failed request does not bill.

`0` means forever for both TTLs, which is what keeps a filled database free.
Prices move, so an account that follows them wants a TTL here or a `sync_*`
call at the call site.

Logging is not configured here. A library that installs a log handler has
decided how its caller's application logs, so the SDK installs none: call
`scrydex.utils.setup_logging()` once in your own entry point, or pass
`log_level` and `log_handler` to `client.run()`. See
[examples/12_setup_logging.py](examples/12_setup_logging.py).

## License

MIT. See [LICENSE](LICENSE).
