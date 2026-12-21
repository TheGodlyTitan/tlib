# Tests

```
tests/
├── conftest.py              the tier hook, the shared engine and session,
│                            `import_deltas`, and the autouse resets
├── fakes.py                 FakeAPI, game_sections, api_sections
├── test_strata.py           lib/ and the leaves, imports downward only
├── test_short_imports.py    nothing spells `import icollect.<stratum>`,
│                            across `tests/` as well as `icollect/`
├── test_api_is_client_free.py
│                            no api/ package reaches discord.py
├── api/
│   ├── test_core.py         the providers, the transaction, the rebuilds,
│   │                        the six singletons, start/stop_jobs
│   ├── accounts/            the lifecycle, the status cache, the package,
│   │                        the cache and retention config
│   ├── achievements/        the definitions, the index, evaluation,
│   │                        the reward and the board
│   ├── analytics/           the five stat reads the admin panel renders
│   ├── content/             test_query.py: what CardQuery renders.
│   │                        test_service.py, test_find.py and
│   │                        test_require.py: ContentService, its find and
│   │                        its four resolve-or-raise lookups.
│   │                        test_lookup_errors.py: the not-found family.
│   │                        catalog/: the graph, the integrity checks
│   │                        and every dimension index. sync/: a fresh sync, a
│   │                        resync that changes nothing, print ID reuse,
│   │                        additions and removals
│   ├── dailies/             the claim, the streak, the reward table
│   ├── economy/             the buffer, the three directions, the flush
│   ├── grading/             the submission, the history, the config
│   ├── leveling/            the curve, the reconcile, unlock permanence
│   └── maintenance/         the runner, and the three jobs that used to
│                            be cogs
├── bot/
│   ├── test_extension_*.py  discovery, root imports, import cycles
│   ├── test_error_*.py      the refusal embeds, and the error resolver
│   ├── test_features.py     the name, the switch, the gate
│   ├── test_icons.py        the registry and its coverage report
│   ├── test_icon_domains.py one domain per registry file
│   ├── test_notify.py       the notification preferences gate
│   ├── test_respond.py      sending, following up, editing a deferral
│   ├── test_tree.py         the command syncer
│   ├── config/              the extension loader config
│   ├── ui/                  buttons, selects, modals, rendering,
│   │                        forwarding, shadowing, and the ui/ boundary
│   └── cogs/                one directory per cog, thirteen of them:
│                            accounts/ achievements/ admin/ binder/
│                            catalog/ dailies/ draw/ grading/ leveling/
│                            payments/ profile/ settings/ wishlist/
├── config/                  test_loaders.py, the composition root
├── database/
│   ├── factories.py         build_*, unpersisted rows with derived IDs
│   ├── helpers.py           persist / as_fields / ids
│   ├── conftest.py          the make_* row makers, and the chain
│   ├── contracts.py         reusable repository behaviour suites
│   ├── test_schema.py       verify_schema against the models, on an
│   │                        engine the module owns
│   ├── test_migrations.py   the real Alembic env, synchronously
│   ├── test_utc_datetime.py the column type that keeps a datetime aware
│   └── repositories/
│       ├── conftest.py      one fixture per repository
│       └── test_*_repository.py
├── flows/                   the real pipeline booted once, then /start, a
│                            delete, a restore, three draws and a level
├── lib/                     the four enums that carry behaviour, and the
│                            version string
├── pools/
│   ├── conftest.py          the weighted catalog, a store, pool factories
│   ├── test_config.py       filter parsing, validators, the shipped YAML
│   ├── test_filter.py       per-field matching and the level predicates
│   ├── test_walker.py       rates, pruning, pruning/matching equivalence
│   ├── test_pool.py         the roll table, zero odds, the distribution
│   ├── test_builder.py      prune_zeros, strict validation, the odds audit
│   ├── test_reports.py      odds formatting, tables, rows, the reporter
│   └── test_manager.py      build, access, on-demand reports, rebuild
├── startup/                 startup() and its five phase helpers, driven
│                            through what each one constructs
└── utils/
    └── logging/             the handler setup, and the startup report
```

Every one of those directories carries an `__init__.py`, which is what
lets two suites hold a `test_service.py` each.

`asyncio_mode = "auto"`, so `async def` tests need no marker, and
`xfail_strict` is on: an xfail that starts passing fails the run until its
marker goes. Reasons for skips and xfails print by default (`-ra` in
`pyproject.toml`).

Three suites are documented where their subject is, not here: the `draw`,
`admin` and `catalog` sections of `icollect/bot/cogs/draw/README.md`,
`icollect/bot/cogs/admin/README.md` and `icollect/api/content/README.md`.
What follows is the tiering, the fixture contract, and the database,
accounts and pools machinery, which is shared and worth reading before
adding to any of them.

## Tiers

Every test carries `unit` or `integration`, and
`pytest_collection_modifyitems` in the root conftest applies it from the
fixtures the test resolves. `session` or `engine` makes it
`integration`, because resolving either builds schema; anything else
makes it `unit`. `slow` goes on top of whichever tier
`database/test_migrations.py` landed in.

**Never write `unit` by hand.** The hook fails the whole run on a
hand-written `unit` that resolves `session` or `engine`, since that is a
pairing it cannot produce itself. A test in the wrong tier is a test
asking for the wrong fixtures; change what it resolves.

A directory name says nothing about a tier. `tests/<package>/` states
the subject and the marker states the cost.

`flow` is the one marker written by hand. It sits module-wide on the
three files in `tests/flows/` and on three tests in
`tests/api/test_core.py`. What makes a flow test a flow test is the call
it makes: it boots the real pipeline over a scratch database of its own,
so it resolves neither database fixture and nothing it asks for reports
what it costs. The hook leaves a `flow` test out of `unit` rather than
adding it, because `-m unit` is what runs on every push and a full
catalog sync has no business there.

Quote a tier count from a serial run. `-n auto` drops the `deselected`
line.

## The engine and the session

One engine per session, one savepoint per test. `engine` builds the 24
tables once behind a `StaticPool`, which holds a single `:memory:`
connection open so the second checkout is not a second, empty database.

`session` restores the per-test isolation that buys: it opens an outer
transaction on its own connection, joins it with
`join_transaction_mode="create_savepoint"`, and rolls it back on
teardown. A commit inside the test releases a savepoint rather than
ending the outer transaction, so `commit` and `flush_transactions` still
mean what they meant and the rollback still reaches what they wrote.

**Use `session` for anything that happens inside a transaction.** The
rollback puts the rows back, and nothing else has to.

**Shadow `engine` function-scoped in your own module when the schema,
the engine or the transaction boundary is the subject.** That rollback
belongs to `session`'s transaction, so it reaches nothing that gets to
the engine another way. Two modules do exactly that, on purpose:

| Module | Why it owns an engine |
|---|---|
| `tests/database/test_schema.py` | Nine tests build drift by running the DDL that caused it, and a dropped column or table is not something a rollback puts back |
| `tests/api/test_core.py` | It binds its own sessionmaker to the engine, because the real commit boundary is its subject, so its commits are real and its rows would outlive the test |

A local `engine` changes no test signature and no conftest, and the tier
hook keeps working because the fixture name is still `engine`. It costs
about two seconds.

## Process state

Four autouse fixtures in the root conftest restore the process-scoped
singletons `iCollectAPI.__init__` configures, because any test that
builds a configured API replaces them for every test after it:
`_reset_transaction_buffer` (which also restores the bound, since the
buffer is configured in place rather than replaced),
`_reset_status_cache`, `_reset_achievement_index` and
`_reset_payment_throttle`. A fifth, `_reset_factory_sequences`, restarts
the factory ID counters, so a failure message names `card_2` tomorrow as
well as today.

`flush_transactions` is the one that is not a reset: it writes what is
buffered, which is what a test calls before reading `payment_history`.

## Import probes

Five modules guard an import rule by asking what a module adds to
`sys.modules`, and `sys.modules` is process-wide: pytest has loaded the
bot long before any of them runs. Each of those checks used to spawn an
interpreter of its own, 45 interpreters for 147 seconds of the suite.
`import_deltas` replaced all 45 with one. It is session-scoped, runs a
single subprocess, and returns the whole map: keyed by module name,
valued by the `sys.modules` keys importing it added.

Read a key out of the fixture rather than spawning anything. The targets
are globbed from `icollect/api/` and `icollect/bot/cogs/`, so a new
package joins the map unnamed; a `KeyError` is what says the map and
your module's own list have drifted apart.

One interpreter is not one interpreter per module, and that is the
guarantee the time bought back. `tests/api/test_core.py` keeps one real
subprocess as the cross-check.

## Factories

Every `build_*` draws its identity from a per-entity counter, so two
calls never collide on a primary key or a UNIQUE column, and nothing has
to invent IDs it doesn't care about. Sequences reset before each test, so
generated names are stable across runs.

```python
build_series()                       # tcg_series_1 / "Series 1"
build_series(era=SeriesEra.MODERN)   # tcg_series_2 / "Series 2"
```

## Row makers

`make_<entity>` builds, persists and returns a row, filling in its
parent's foreign key from the content chain below. The value that
distinguishes a row lives at the call site:

```python
async def test_get_by_era_returns_only_that_era(series_repo, make_series):
    vintage = await make_series(era=SeriesEra.VINTAGE)
    await make_series(era=SeriesEra.MODERN)

    assert ids(await series_repo.get_by_era(SeriesEra.VINTAGE)) == {vintage.id}
```

Pass the parent's key explicitly to place a row elsewhere:
`await make_card(set_id=other.id)`.

## The content chain

`series → expansion → set_ → card → print_` are one persisted row each,
and `rarity` hangs off `set_`. Ask for the level you need and everything
above it comes with it.

## Contracts

The content repositories inherit their lifecycle from the base tiers in
`database/repositories/repository.py`, so each contract in `contracts.py`
is written once against the shared method names and runs unchanged against
all five. A test class supplies three fixtures and gets the whole
lifecycle:

```python
class TestSeriesLifecycle(CreateContract, ReadContract, UpdateContract,
                          SoftDeleteContract, HardDeleteContract,
                          CountContract, SearchContract, RelationContract):

    @pytest.fixture
    def repo(self, series_repo): return series_repo

    @pytest.fixture
    def make_row(self, make_series): return make_series

    @pytest.fixture
    def new_fields(self):
        def fields(**overrides): return as_fields(build_series(**overrides))
        return fields
```

`HardDeleteContract` also wants `make_blocker` (persists a child that
holds a RESTRICT against the row), and `RelationContract` wants
`related_row` (a row with every declared relation populated).

**The contracts a class subclasses mirror the tiers its repository
composes.** `TestPrintLifecycle` omits `SearchContract` because
`PrintRepository` omits `SearchableRepository` — so the test file states
the same shape as the production class. Adding a tier to a repository
means adding its contract here, and the suite then holds it to it.

Each file otherwise carries only what is distinctive about its
repository: its filters, its ordering, its child-collection semantics,
and a short `test_*_declares_the_expected_tiers` pinning the class
attributes the inherited behaviour is driven by.

### Deviations

A repository that departs from a contract overrides the single test
covering that departure rather than dropping the suite:

- **skip** — a deliberate difference.
- **xfail(strict)** — a known bug. `xfail_strict` is on, so the run goes
  red the moment the bug is fixed, which is the prompt to delete the
  marker.

There are currently none of either. The only skips come from
`HardDeleteContract`, which skips its three restriction tests where
`make_blocker` is None — nothing holds a RESTRICT against a copy or a
player.

`TestPlayerLifecycle` omits `UpdateContract` rather than skipping inside
it: `update` is inherited and works, but `Player` has no mutable column
for the contract to write — an immutable Discord ID and three managed
timestamps. `test_a_player_has_no_column_update_could_write` pins that, so
adding a column to `Player` fails the suite and prompts adding the
contract back.

## The players repositories

Only `PlayerRepository` runs against `contracts.py`. The other four
compose `PlayerStateRepository` — keyed on `player_id`, with no `id` of
their own — so the id-keyed contracts do not apply, and each is held to
its own behaviour in its own file. Two properties are worth knowing
before reading them:

- **Rows are lazy.** `make_balance` persists a row directly, but the
  repository creates one on first write. A test asserting on
  `count_for(...)` is asserting about which rows exist, which is the
  point of the design.
- **Upserts leave the identity map stale.** Several tests exist only to
  pin that a read after a write returns what the database holds — see
  `test_add_xp_returns_the_total_not_a_stale_row`. If one of those starts
  failing, `_fetch_fresh` has been bypassed somewhere.

## Accounts

`tests/bot/cogs/accounts/` runs the service against the real schema on
in-memory SQLite, sharing the root `session` fixture. A faked repository
layer would only prove the service calls the methods the fake declares,
and the two behaviours most worth pinning — balance rows arriving lazily,
a ban surviving a purge — are properties of the database rather than of
the service.

What *is* faked is Discord. `conftest.py` has a `FakeBot` whose
`get_service` mirrors the real one's construction over the test's own
session, plus a `FakeInteraction` that records what a command sent. It
neither commits nor rolls back: the test session is never committed, so a
rollback would discard the rows the fixtures flushed rather than only the
service's own writes.

Two details to keep in mind when adding to it:

- Command bodies are invoked through `command.callback(cog, interaction)`,
  which bypasses the check decorators and `@defer`. The checks are
  exercised on their own in `test_checks.py`, via `check_predicate`.
- The extension's status cache is process-wide state. An autouse fixture
  restores it after every test, because `setup` replaces it and
  the checks fall back to it — without that, one test's long-TTL cache
  becomes another test's stale status.

## Pools

`tests/pools/` builds a real `Catalog` from the `catalog`
fixture, so the walker is held to the actual object graph rather than a
fake of it. Weights and rarity chances in that catalog are chosen to make
every odds figure an exact fraction, and to make the unfiltered pool total
exactly 1.0 — which is itself the assertion in
`test_an_unfiltered_walk_accounts_for_all_the_odds`. The derivation is
written out as a table in the conftest; `ODDS` and `SET_ODDS` are the
expected values, imported by the tests rather than restated in them.

Two of the eight prints are deliberately undrawable, by different routes:
one print's own chance is zero, the other's card carries no weight. Both
have to be pruned, and neither may ever come back from a roll.

`test_walker.py` ends with a property, not an example:
`test_pruning_admits_exactly_what_matching_admits` runs every filter shape
twice — once through the walker, which decides eligibility level by level
on the way down and skips whole subtrees, and once through
`PoolFilter.matches` over every print in the catalog. A subtree wrongly
skipped is the one way the pruning could be wrong while every other test
still passed, so the two must agree for all of them.

`PrintPool`, `PoolBuilder` and `PoolReporter` need no catalog — they take
odds, a `WalkResult` and a `WalkResult` respectively, all of which a test
writes out directly. Only the filter, walker and manager suites ask for
`store`.
