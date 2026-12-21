# Testing

Credits are the scarce resource in this project, not time and not CPU.
Everything the suite can assert against a response already paid for, it
asserts against one. What is left over is a short live suite that spends
two credits, declares every one of them, and is counted.

So the rule is not "tests do not spend credits" any more. It is
**exactly one group spends, it says what it spends, and a ledger holds
it to that.** The default run is still free, still offline, and still
what CI runs.

## The two groups

`tests/unit/` mirrors `src/scrydex/` and sends nothing.
`tests/integration/` talks to the real API. The division is the path,
not a marker, and `testpaths = ["tests/unit"]` is what makes the default
resolve to the free group.

| Command | Collects | Real API calls |
|---|---|---|
| `pytest` | `tests/unit` only | **none** |
| `pytest tests/unit` | the same thing, said out loud | none |
| `pytest tests` | unit **and** integration | yes |
| `pytest tests/integration` | integration only | yes |

The `integration` marker is registered and applied by directory, so
`pytest -m integration tests` and `pytest -m 'not integration' tests`
both work as explicit filters. Neither is in `addopts`: a marker filter
there would make two of the four commands above report everything
deselected.

Marking by directory rather than with a `pytestmark` per file is what
makes the marker trustworthy. A new file under `tests/integration/` is
in the tier the moment it exists, and a unit test cannot wander into it
by copying a line. The hook that does it carries an `item.path` guard,
which is load-bearing rather than defensive:
`pytest_collection_modifyitems` is called once with *every* collected
item even though the hook lives in a subdirectory conftest, so the
unguarded version marks the unit suite too.

Three things keep the default free, and none of them is a marker filter:

1. **`testpaths`** - the live tests are not collected at all, which is
   stronger than collecting and deselecting them.
2. **The transport block**, on
   `httpx.AsyncHTTPTransport.handle_async_request` rather than on
   `httpx.AsyncClient.send`, so a suite answering with
   `httpx.MockTransport` is already offline and goes on working.
   Anything mis-filed under `tests/unit/` that reaches for a socket
   raises `BlockedRequest` naming the test that tried, the method and
   the URL - never a header, which is where the key is.
   `tests/unit/conftest.py` holds it; `tests/unit/test_offline.py` is
   what holds it to it.
3. **`--refresh-payloads`** - the one expensive mode is behind a flag of
   its own, and `--credits N` caps a session at collection.

## Where a test lives

The layout is a mirror of `src/scrydex/`, so a test is findable from the
path of the thing it asserts. Three clauses settle it, in order:

1. **A test of one module** lives at `tests/unit/<that module's path>`.
2. **A test of a contract written once and inherited by six games**
   lives with the module that writes it, parametrised over the games.
3. **A test of what one game does alone** lives at
   `tests/unit/<game>/`.

Clause 2 is the one that needs stating, and it is what keeps a seventh
game a row rather than a folder. Without it the mirror forces one
shared contract into six near-identical game folders, which is the
duplication an earlier round spent its time removing - and that version
had drifted, covering three of the six games. Only `pokemon/` and
`one_piece/` have folders, because they are the only games with code
of their own.

Helpers never sit beside tests. `tests/support/` holds the fakes, the
builders, the recorded payloads and the shared `CASES` table, and
nothing under `tests/` holds a fixture except a `conftest.py`. The
layout itself, and the commands, are in
[../tests/README.md](../tests/README.md); they are not restated here.

## What the suite asserts, and how

`core/cards.py` writes the retrieval contract once and six games
inherit it, so it is asserted once, over every game that has it. What
a game does differently is a row in the shared `CASES` table: which
model a payload validates into, and whether the API serves it
`expansions/{id}/cards` and the expansion collection. The entity store
is the same idea one layer down - `CardRepository` and
`ExpansionRepository` hold every query a game's tables are read and
written with, and what a game contributes is only its two models and its
table prefix, both passed to the constructor, so the round trip is one
parametrisation over six rows. It replaced three per-game storage
suites that were identical assertion-for-assertion and covered three of
the six games; the two it added coverage to, Lorcana and Riftbound,
are where it immediately found a missing `fetched_at`.

Four assertions in the suite are worth not losing, because each catches
a mistake the obvious version of the test misses:

- **Paths, not calls.** `FakeHTTP` records every path it is asked for,
  so "served from storage" is asserted as *no request was made*, and a
  page walk is asserted as *two requests for 101 records*. Credits are
  what the assertions are denominated in, in both groups: the live suite
  counts them at the socket.
- **The record, not the replay.** Two things can answer a second `get`
  without a request: the entity record, and the stored response the
  record was built from. The tests that say `from_its_record` delete the
  stored body first, which is the only way to tell the two apart - a
  `get` that never consults the entity store passes every other test in
  the file.
- **A real socket for the receiver.** The webhook receiver binds port 0
  and speaks over a real connection, because a mock would paper over the
  three things worth asserting: that the signature is computed over the
  bytes that arrived, that the `200` is written before a handler runs,
  and that a redelivery does not run one twice.
- **Shape, not values, in the live suite.** A price, a `market` figure,
  an image URL and `fetched_at` all move on their own, so comparing a
  live card field for field against a recorded payload is a test that
  fails for being right. What is asserted is that the API still sends
  the keys the models require and that the models still accept what
  arrives.

## What a live run costs

A request costs one credit per request and not per result - a card, an
expansion, a sealed product, a listings page. Price history costs three
and Vision costs five; `GET /account/v1/usage` costs nothing, which is
why the live suite begins with the one request that proves the key, the
team ID, the headers and the base URL for free. The prices are
[usage.md](usage.md)'s and are not restated here.

| Command | Credits | What for |
|---|---|---|
| `pytest` | **0** | nothing is sent |
| `pytest tests`, `pytest tests/integration` | **2** | one live card fetched and validated, plus a 404. Between them: auth, headers, base URL, status mapping, the envelope, model validation, the storage write and the storage read |
| `pytest tests/integration --refresh-payloads` | **12** | the two above, plus re-fetching the ten committed payloads |

A 4xx bills and a failed attempt does not, so the 404 is a purchase
rather than an accident. Two credits is a normal cost of testing rather
than an exceptional purchase: a live suite that is expected to be run is
healthier than one that costs nothing because nobody dares.

**The ledger is what keeps that table a promise rather than a
description.** Every request is counted at
`httpx.AsyncHTTPTransport.handle_async_request` - the socket, so a retry
is a second request and shows as one - and priced by the endpoint its
path names, so what is reported is credits. Each live test declares what
it costs with `@pytest.mark.credits(n)`; a test that sent more than it
declared fails, and the run ends with a receipt of one line per test and
a total. `--credits N` adds the declarations up at collection and
refuses a session that would exceed `N` before anything is sent.

The ledger, the directory guard and the cap are themselves asserted
offline, in `tests/unit/test_ledger.py`, on a throwaway tree with the
real conftests copied into it. A credit guard that has never been seen
to fire is a guard nobody should trust.

## Payloads

One recorded response per game, committed, with the API's
`{"data": ...}` envelope stripped. The committed set is small on
purpose: these are what the models and resources are asserted against,
not an archive - and they stay real because the live suite re-fetches
them on demand rather than because anybody remembers to.

Nothing in `payloads/` is hand-edited. A test that needs a broken or
unusual payload builds one from a copy of the recorded one, in the test,
where the mutation is visible - a hand-edited payload file is a test
passing against fiction.

A card payload carries its whole expansion, so one file per game gives
both models, and it is also why the expansions table fills for free: see
[resources.md](resources.md).

`--refresh-payloads` re-fetches the ten, by the same record IDs, and
writes them back. It asserts nothing, and that is the design: the
sequence is **refresh, read `git diff tests/support/payloads/`, then run
`pytest`**, and it is fixed in that order. The diff is the drift report
this project has never had; the unit run afterwards is the verdict. A
refresh that overwrote the payloads and then passed would adopt a real
API change silently, which is why it is a flag typed by a person, never
a fixture, never a schedule and never CI. The steps are in
[../tests/README.md](../tests/README.md).

## Recorded defects

**None at present.** A defect that is found and not yet fixed is
recorded as an `xfail(strict=True)`, never as a skip or a softened
assertion. Strict is the point: the mark fails the moment the defect is
fixed, so it comes off with the fix rather than outliving it.
`xfail_strict = true` is configured; there is nothing to apply it to.

The last three came off on 2026-11-23. They recorded that
`RiftboundCard`, `LorcanaExpansion` and `RiftboundExpansion` declared no
`fetched_at` where every other game's models do, and the parametrised
storage suite is what made closing them worth doing.

## Running it from a clone

`pyproject.toml` puts `src` on `pythonpath`, so `pytest` works in a
clone with nothing installed; `tests` is on it too, so
`from support.fakes import ...` resolves under
`--import-mode=importlib`. That matters while the declared floor is
above the interpreter a contributor happens to have and
`pip install -e .` refuses below it: the suite still runs, and CI
installs properly anyway.

## CI

CI runs `ruff`, `mypy` and `pytest` with no credentials and no network,
on every push and pull request. There is no `secrets` reference in the
workflow, and that is deliberate rather than an omission: a contributor
must never be able to spend the maintainer's credits, and a fork has
none of its own to spend.

The test step is a bare `pytest`, which `testpaths` resolves to
`tests/unit` - so the live tests are not collected in a check at all,
and reaching one would take a path argument the workflow does not pass.
The transport block means the group it *does* collect cannot send
either. Nothing in a check can reach the API even by mistake.

The step carries a coverage floor:

```
pytest -q --cov --cov-report=term-missing --cov-fail-under=97
```

The floor is measured and not chosen - 97.77% on 2026-11-23, rounded
down to the whole point below it - and it is a ratchet rather than a
target. It says coverage cannot silently fall. Raise it when a suite
lands; never lower it to make a push go green.

A run that spends credits is made by hand, by the maintainer, and is
forbidden in a check rather than deferred.
