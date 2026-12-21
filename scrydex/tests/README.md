# The test suite

Two groups, divided by what they cost. `tests/unit/` mirrors
`src/scrydex/` and never sends a request. `tests/integration/` talks to
the real API, declares what it spends, and is counted by a ledger that
prints the receipt.

**The split is the directory.** A bare `pytest` is everything; the
group is a path argument.

## The three commands

| Command | Collects | Real API calls |
|---|---|---|
| `pytest` | everything | yes, if credentials are set |
| `pytest tests/unit` | the free group | **never** |
| `pytest tests/integration` | the live group | yes, if credentials are set |

Spending nothing is **said out loud by naming `tests/unit`**, not by a
flag somebody has to remember, and not by a default that reads as the
whole suite while being half of it. That is what CI runs, and what to
run while working on the SDK.

`pytest` without `SCRYDEX_API_KEY` and `SCRYDEX_TEAM_ID` in the
environment is still free: the live group's session fixture skips rather
than fails, so a fresh clone and a pull-request check both see the free
suite and a handful of skips. With credentials exported, a bare `pytest`
spends — see the table below for exactly what.

The marker is registered and applied by directory, so the filters exist
too, for when a group is wanted out of a run that is already selected
some other way:

```bash
pytest -m integration        # the live group, the long way round
pytest -m 'not integration'  # the free group, the long way round
```

Three things keep the free group free:

1. **The path** — `pytest tests/unit` collects nothing under
   `tests/integration/`, which is stronger than collecting and
   deselecting it.
2. **The transport block** in `tests/unit/conftest.py`, on
   `httpx.AsyncHTTPTransport.handle_async_request` rather than on
   `AsyncClient.send`. Anything mis-filed under `tests/unit/` that
   reaches for a socket raises `BlockedRequest`, naming the test, the
   method and the URL — never a header, which is where the key is. A
   suite answering with `httpx.MockTransport` is already offline and
   goes on working.
3. **`--refresh-payloads`** — the one expensive mode is behind a flag of
   its own, and `--credits N` caps a session at collection.

## Where a test lives

Three clauses, in order.

1. **A test of one module** lives at `tests/unit/<that module's path>`.
   `src/scrydex/api/http.py` → `tests/unit/api/test_http.py`.
2. **A test of a contract written once and inherited by six games**
   lives with the module that writes it, parametrised over the games.
   `core/cards.py` is written once, so `tests/unit/core/test_cards.py`
   holds one assertion over six rows — not six files.
3. **A test of what one game does alone** lives at
   `tests/unit/<game>/`. Pokemon's listing snapshots are Pokemon's, so
   `tests/unit/pokemon/test_listings.py`.

Clause 2 is the one that needs stating. Without it the mirror forces one
shared contract into six near-identical game folders, and a seventh
game stops being a row in a table. Only `pokemon/` and `one_piece/`
have folders of their own, because they are the only games with code of
their own — listings, sealed products, language paths. The other four are
rows.

Helpers never sit beside tests. `tests/support/` holds the fakes, the
builders, the recorded payloads and the six-game `CASES` table, and
nothing under `tests/` holds a fixture except a `conftest.py`.

```text
tests/
├── README.md
├── conftest.py        the flags for the live tier
├── support/           helpers, fakes, builders, payloads
│   ├── payloads.py    payload(), stamped(), FETCHED_AT
│   ├── fakes.py       FakeHTTP, fake_client, fake_namespace
│   ├── cases.py       the six-game CASES table, Wired, USAGE
│   ├── prices.py      the price and population-report fixtures
│   └── payloads/      the recorded JSON, envelope stripped
├── unit/
│   ├── conftest.py    the transport block, the database template
│   └── <mirror of src/scrydex/>
└── integration/
    ├── conftest.py    credentials or skip; one cache per session; the ledger
    ├── test_usage.py  free
    ├── test_pokemon.py   priced, capped, named
    └── test_refresh.py   collected only with --refresh-payloads
```

## What a live run costs

`docs/usage.md` prices a request per request and not per result: a card,
an expansion, a sealed product or a listings page costs one credit, price
history costs three, Vision costs five, and `GET /account/v1/usage`
costs nothing.

**This table is a budget, not a description.** A change that raises a
number is a decision somebody takes with the number in front of them.

| Command | Requests | Credits |
|---|---|---|
| `pytest tests/unit` | 0 | **0** |
| `pytest` with no credentials set | 0 | **0** |
| `pytest`, `pytest tests/integration` | 4 | **2** |
| `pytest tests/integration --refresh-payloads` | 14 | **12** |
| the first refresh, adding the graded card | 15 | **13** |

The four requests of a plain live run are the session client's startup
read, `test_usage.py`'s own read — both free — and the two priced ones:

| Test | Requests | Credits |
|---|---|---|
| `test_usage.py` — the key and the team ID are accepted, `AccountUsage` parses a real body, the plan is read | 1 | **0** |
| `test_pokemon.py` — one recorded card ID fetched live and validated into `PokemonCard`, its key set compared against the recorded payload, then a second `get` on the same client asserting no further request | 1 | 1 |
| `test_pokemon.py` — a card ID the API has no record of raises `NotFoundError` | 1 | 1 |

Two credits buys the whole live path: auth, headers, base URL, status
mapping, the envelope, model validation, the storage write and the
storage read. A 4xx bills and a failed attempt does not, so the 404 is a
purchase rather than an accident.

The session cache is what keeps it at two. One client on one fresh cache
for the whole session means a second `get` of the same record inside one
run is served from storage, so the suite costs the number of distinct
records it names and not the number of times it names them. Fresh per run
rather than reused across runs: a cache that survived would serve
yesterday's body and hide the API change this suite exists to find.

With `SCRYDEX_API_KEY` or `SCRYDEX_TEAM_ID` resolving to nothing, the
session fixture skips rather than fails. That is what a clone with no
credentials sees, and it is why a bare `pytest` is free there. CI does
not rely on it: it names `tests/unit`.

**Resolving** is `get_env_fallback`, the same reader `ScrydexConfig`
uses: the environment first, then a `.env` **in the directory pytest was
run from**. So `.env` at the repository root works, and `pytest` from the
repository root is the way to run the live tier. From anywhere else the
tier skips — and that skip is honest, because `Scrydex(...)` would not
have found the credentials either.

## The ledger, and the cap

Every live request is counted at the socket —
`httpx.AsyncHTTPTransport.handle_async_request`, the same seam the unit
suite's block sits on — so the count is requests the SDK made and not
requests a test meant to make. A retry is a second request and shows as
one. Each request is then priced by the endpoint its path names, so what
the ledger reports and checks is **credits**.

Each live test declares what it costs:

```python
@pytest.mark.credits(1)
async def test_the_recorded_card_still_arrives(scrydex, ledger): ...
```

Spending more than that fails the test — "correct the declaration or the
test" — because a declaration that is wrong once is a declaration that
drifts for months. Spending less is not a failure: it is the session
cache working. The receipt prints at the end of the run, one line per
test and a total, which is what makes "what does the live suite cost?" a
question with an answer rather than an estimate.

`--credits N` is the optional cap. The declarations are added up **at
collection**, so a session that would spend more than `N` is refused
before a single request:

```bash
pytest tests/integration --credits 2
pytest tests/integration --refresh-payloads --credits 12
```

Saying the number out loud before a refresh is the gesture worth making.

All of this is itself tested, offline and for nothing, in
`tests/unit/test_ledger.py`: the directory guard, the declaration check,
the cap, the price list and the credentials skip, each run on a
throwaway tree with the real conftests copied into it verbatim.

## Refreshing the payloads

`tests/support/payloads/` holds ten recorded responses, one record from
one endpoint each, and they are what the offline suite asserts against.
`--refresh-payloads` re-fetches them — the **same record IDs**, not
better ones, because a refresh that chose a different card would
invalidate every ID hardcoded in the unit suite.

**The order is what makes this a drift report rather than a way of
hiding drift.** Three steps, and the second one is a person:

1. `pytest tests/integration --refresh-payloads --credits 12` fetches and
   writes. It asserts nothing about what it wrote.
2. **`git diff tests/support/payloads/` is read.** An empty diff means
   the API sent what it sent last time. A non-empty diff *is* the drift
   report — a renamed field, a new key, a dropped one, all visible as
   text.
3. `pytest` is run against the new payloads. A failure there is the
   models disagreeing with the API, which is exactly the finding worth
   paying for.

Nothing is committed until step 2 has been read. A refresh that
overwrote the payloads and then passed would adopt a real API change
silently, which is the opposite of what a suite is for — hence a flag and
not a fixture, and no automated path, not a schedule and not CI, that can
trigger one.

Two findings are already waiting for the first refresh.
`one_piece/product.json` is not a recorded One Piece response at all: it
is the Pokemon sealed shape over a recorded One Piece expansion, because
no One Piece sealed response has ever been captured. And `card.json` and
`mtg/card.json` carry `prices: []` and no `pop_reports` key, which is
what forces the hand-written price fixtures in `support/prices.py` to
exist.

A refresh changes files; adding one is separate. `graded_card.json` — a
card chosen for carrying both prices and a population report — is one
further request, and the card has to be *chosen* rather than defaulted,
so `GRADED_CARD_ID` in `tests/integration/test_refresh.py` is `None`
until somebody sets it. Nothing is sent for that row while it is.

## Payloads are not hand-edited

A test that needs a broken or unusual payload builds one from a copy of
the recorded one, in the test, where the mutation is visible. A
hand-edited payload file is a test passing against fiction. The committed
set is small on purpose, and now for a second reason: the live suite is
what keeps it real, so ten files kept fresh beat an archive nobody
re-fetches.
