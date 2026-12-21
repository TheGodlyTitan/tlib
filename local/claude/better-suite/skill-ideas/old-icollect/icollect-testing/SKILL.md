---
name: icollect-testing
description: >
  How a test for this repo is structured, named and built, and which fixtures and
  factories it must use. Use when adding a test module or a test, when adding a
  fixture or factory, when deciding whether to fake a collaborator, and when
  reviewing a test for structure. `icollect-imports` owns a test module's import
  block, `icollect-docstrings` owns any docstring anatomy, and `icollect-writing`
  owns the sentences; `tests/README.md` is the fixture inventory this skill points
  at rather than repeats.
---

# iCollect Testing

A test earns its place by failing when one behaviour breaks. Everything below
serves that: the name says which behaviour, the fixtures build the real thing so
the failure is real, and the layout puts the test where someone changing that
behaviour will find it.

The suite runs against real schema on in-memory SQLite. Faking is the exception
and always carries its reason.

## Precedence

When rules collide, in this order:

1. **The test fails when the behaviour breaks.** A test that passes either way is
   worse than no test, because it reports coverage it does not have.
2. **The real object over a fake.** See **Faking**.
3. **These rules.**
4. **Consistency with the suite you are adding to.**

## Where a test goes

`tests/<package>/`, mirroring the package it pins. An extension goes in
`tests/bot/cogs/<name>/`. Every directory carries an `__init__.py`, which is
what lets two suites hold a `test_service.py` each.

**A test module is named for the behaviour it pins, not mechanically after the
source module.** Often those coincide (`pools/pool.py` and `test_pool.py`), and
often they do not:

| Test module | What it pins |
|---|---|
| `tests/cache/test_graph.py`, `test_integrity.py`, `test_queries.py` | three behaviours of `cache/`, matching none of its five module names |
| `tests/pools/test_config.py` and `test_filter.py` | one subpackage, `pools/config/`, split by concern |
| `tests/bot/cogs/draw/test_presentation.py` | `bot/ui/views/draw.py` and `broadcast.py` together |
| `tests/bot/cogs/draw/test_antibot.py` | the whole `antibot/` subpackage |

The test: you can say in one phrase what the file pins. If you cannot, the file
is holding two subjects.

## A test function

Module-level `def test_*` or `async def test_*`, annotated `-> None`. All 1124
carry that annotation. `asyncio_mode = "auto"`, so an `async def` test needs no
marker.

**The name is a sentence: subject, verb, expected outcome.** Four to eight words
after `test_` is the working range, and the mean is 6.4.

```python
async def test_get_all_excludes_soft_deleted_rows(repo, make_row) -> None:
async def test_add_xp_returns_the_total_not_a_stale_row(level_repo, player) -> None:
async def test_pruning_admits_exactly_what_matching_admits(store, defn) -> None:
```

`test_update` and `test_it_works` are not names. Neither tells you what broke
when it goes red.

**No docstring by default.** The name carries the claim, and 53 of 1124 tests
have one. Add one only to record a *why* the name cannot: what the original
failure was, or why the case exists at all.

```python
async def test_soft_delete_column_is_reported(engine, table) -> None:
    """
    A content table missing `deleted_at` is named, per table.

    Parametrised over all five tables the mixin covers: the original
    failure named only `series`, but every one of them had drifted,
    and a check that noticed just the first would have let the next
    four through.
    """
```

`icollect-docstrings` governs its anatomy and `icollect-writing` its sentences.

## Functions, not classes

Functions by default. Of 1124 tests, 1035 are module-level functions and 35 are
methods on the 16 `Test*` classes. The remaining 54 are the contract mixin
methods described below, which those classes inherit rather than write. Every one
of the 16 exists for one of exactly two reasons.

**To inherit the repository contracts.** Seven `Test<Entity>Lifecycle` classes in
`tests/database/repositories/` subclass the mixins in `contracts.py` and
supply their fixtures. See **Contracts**.

**To group one named scenario.** The class name is the scenario and the docstring
states it, as in `TestMissingColumn` ("`compare_schema` on a table that exists
but lacks a model column") and `TestUpgradeFromLegacySchema` ("`alembic upgrade
head` against a database missing the mixin columns"). Nine classes across
`test_schema.py` and `test_migrations.py`.

A class used only to group tests that share nothing is a namespace, not a
scenario. Leave those at module level.

## Factories and row makers

Two layers, both in `tests/database/`, and both reused by every other suite
that needs rows. `tests/README.md` is the inventory; use it rather than reading
the source to find out what exists.

**`build_<entity>(parent_id, **overrides)`** returns an unpersisted row, in
`factories.py`. Identity is sequence-derived, never a literal, so two calls never
collide on a primary key or a UNIQUE column. The parent's key is a required
positional parameter; a root entity (`build_series`, `build_player`) takes none.

**`make_<entity>`** is a fixture returning an async closure that builds,
persists and returns the row, defaulting its parent to the single-row fixture one
level up. Pass `<parent>_id=` to place the row elsewhere.

```python
@pytest.fixture
def make_card(session: AsyncSession, set_: ExpansionSet) -> Make[Card]:
    """
    Build and persist a Card. Defaults to the `set_` fixture as parent;
    pass `set_id=` for any other.
    """
    async def make(**overrides) -> Card:
        row = build_card(overrides.pop("set_id", set_.id), **overrides)
        await persist(session, row)
        return row
    return make
```

**The value that distinguishes a row lives at the call site**, not in a fixture
named for it:

```python
vintage = await make_series(era=SeriesEra.VINTAGE)
await make_series(era=SeriesEra.MODERN)

assert ids(await series_repo.get_by_era(SeriesEra.VINTAGE)) == {vintage.id}
```

Adding an entity means adding both layers, plus a single-row fixture if anything
hangs off it. A new factory that hardcodes an ID breaks the guarantee the other
thirteen provide.

## Fixture naming

- **A fixture returning a value is named for the value:** `store`, `catalog`,
  `config`, `service`, `walker`, `bot`, `interaction`, `rng`.
- **A fixture returning a factory is `make_<thing>`:** `make_series`,
  `make_pool`, `make_service`. Annotate it `Callable[..., X]`, or the `Make[T]`
  protocol for the async row makers.
- **A repository fixture is `<entity>_repo`:** `series_repo`, `expansion_repo`.
- **An autouse fixture takes a leading underscore**, because no test names it:
  `_reset_factory_sequences`, `_reset_shared_cache`. Both of the two follow it.
- A name shadowing a builtin or keyword takes a trailing underscore: `set_`,
  `print_`.

`engine` and `session` live in the root `tests/conftest.py` so every suite can
reach them without a `pytest_plugins` hop, which pytest only permits at the
root. `engine` is session-scoped and builds the schema once; `session` hands
back the per-test isolation that gives up, by joining an outer transaction and
rolling it back. Neither is redefined in a suite's own conftest.

**One exception, and it is a module rather than a conftest.** A module whose
subject is the schema, the engine or the transaction boundary shadows `engine`
function-scoped in the module itself, because the savepoint rollback belongs to
`session`'s transaction and reaches nothing that gets to the engine another
way. Shadow it under the same name, so the tier hook still reads it.

## Faking

**Build the real thing.** The default is real schema, real repositories, a real
`Catalog`. A faked catalog or repository layer proves only that the code calls
the methods the fake declares, which is not the behaviour worth pinning.

**No mock library.** Zero of the 39 hand-written doubles use `unittest.mock`,
`MagicMock`, `AsyncMock` or `mocker`, and neither may a new one. Write a small
class carrying only the attributes the subject reads.

A double is justified by one of three reasons:

| Reason | Example |
|---|---|
| There is no real one to build. Discord is a gateway. | `FakeBot`, `FakeInteraction`, `FakeUser` in `tests/bot/cogs/accounts/conftest.py` |
| Another suite owns that behaviour. | `FakePoolManager` in `tests/bot/cogs/draw/conftest.py`: `PrintPool` takes odds directly, so the draw suite states the odds it wants and leaves what a walk produces to `tests/pools` |
| The subject is a pure function and the real object would drag in the world. | `FakeCard` / `FakePrint` / `FakeResult` in `test_colors.py`, three frozen dataclasses for a function that does arithmetic on an enum and a float |

Anything else gets built for real.

**State the reason wherever it is not self-evident.** A stand-in for Discord
speaks for itself and the suite leaves it bare. The other two reasons do not, and
both are written down where they occur: the pool exception in a comment heading
`tests/bot/cogs/draw/conftest.py`, the pure-function case in a comment
above the three dataclasses in `test_colors.py`. A double that is neither
obviously Discord nor explained is the defect this rule catches.

Doubles used across a suite go in its `conftest.py`; a double used by one module
stays in that module.

**Name a stand-in `Fake<Thing>`, after the thing it stands in for.** A bare
`Cache` or `Card` class inside a test module shadows the real name, so a
traceback stops telling you which one you are looking at. The prefix costs four
characters and removes that.

Never `Mock<Thing>`: a mock verifies interactions, this suite verifies output
instead, and the name would invite the practice the **Faking** default exists to
prevent.

Two exceptions:

- **A double named for what it does, not what it replaces**, keeps that name:
  `ExplodingChannel` (`test_presentation.py:72`) raises on send, and
  `_FailingService` (`test_auto_purge.py:257`) fails a purge. Renaming either to
  `Fake...` would lose the only thing its name tells you.
- **Known stragglers predate this rule:** every double in `tests/bot/` (15,
  named `Section`, `Unswitched`, `Config`, `Icons`, `Response`, `Client`, `User`,
  `Interaction`, `Tree`, `Command`, and three `*Cog` classes) and in
  `tests/bot/cogs/admin/` (7, named `Card`, `Print`, `Cache`, `Pools`,
  `Bot`). Rename one when you are already editing it; do not sweep them.

**`monkeypatch` is for process state, not collaborators:** an environment
variable, the clock, a module attribute. All 19 uses are of that kind.

## Contracts

The content repositories inherit their lifecycle from the base tiers in
`database/repositories/repository.py`, so each contract in
`tests/database/contracts.py` is written once and runs against all of them.

**The contracts a class subclasses mirror the tiers its repository composes.**
`TestPrintLifecycle` omits `SearchContract` because `PrintRepository` omits
`SearchableRepository`, so the test file states the same shape as the production
class. Adding a tier to a repository means adding its contract here.

A repository that departs from a contract **overrides the single test covering
that departure** rather than dropping the suite:

- `@pytest.mark.skip` for a deliberate difference.
- `@pytest.mark.xfail(strict=True)` for a known bug.

Both carry a reason string, because `-ra` prints it. There are currently no
instances of either; the only skips come from `HardDeleteContract` where
`make_blocker` is None.

Each repository's own file then carries only what is distinctive about it: its
filters, its ordering, its child-collection semantics, and a short
`test_*_declares_the_expected_tiers`.

## Tiers and markers

**A tier is computed, never written.** `pytest_collection_modifyitems` in the
root conftest marks a test `integration` where it resolves `session` or
`engine` and `unit` where it resolves neither, so the tier states what a test
uses rather than claiming where it sits. `slow` goes on top for the migration
suite.

**Never write `unit` on a test.** The hook fails the whole run on a
hand-written `unit` that resolves a database fixture, since that is a pairing
it cannot produce itself. A test in the wrong tier is a test asking for the
wrong fixtures; change what it resolves.

A directory name states the subject and says nothing about a tier. One
`tests/<package>/` holding both tiers is correct, not a defect.

**`flow` is the one marker applied by hand.** A flow test boots the real
startup pipeline over a scratch database of its own, so it resolves neither
database fixture and nothing it asks for reports what it costs. Apply it
module-wide with `pytestmark`. The hook then leaves that test out of `unit`,
because the `unit` tier is what runs on every push and a full catalog sync has
no business there.

## What `pyproject.toml` settles

Six settings are deliberate, and each forbids something:

| Setting | A test may rely on | And must not |
|---|---|---|
| `asyncio_mode = "auto"` | `async def` running without a marker | add `@pytest.mark.asyncio` |
| `--strict-markers --strict-config` | an unknown marker failing the run | invent a marker without registering it |
| `xfail_strict = true` | a fixed bug turning the run red | leave a passing xfail in place; delete the marker |
| `-ra` | skip and xfail reasons being read | give a marker no reason, or a reason that says nothing |
| `markers` | selecting a tier with `-m` | hand-write a computed tier, or use a marker with no line here |
| no `-n auto` in `addopts` | a local run staying in one process | add it. Every worker rebuilds the session-scoped fixtures its own tests touch, so a one-directory run pays that setup per worker. The workflow passes it per job instead |

## Not this skill

- **The import block**, including relative within a suite and absolute across
  suites: `icollect-imports`, which covers tests at lines 161-165.
- **Docstring anatomy** for a fixture, factory or scenario class:
  `icollect-docstrings`.
- **The sentences** in any docstring or comment: `icollect-writing`.
- **What fixtures exist**, and the reasoning behind the content chain, the
  players repositories, the accounts fakes and the pools catalog:
  `tests/README.md`. Read it before adding to those suites.
- **`tests/README.md`'s own structure:** `icollect-readme`.

## Checklist

- [ ] The test fails if you break the behaviour it names. Check by breaking it.
- [ ] Lives in `tests/<package>/`, in a module whose subject you can state
      in one phrase, in a directory with an `__init__.py`.
- [ ] Module-level function, annotated `-> None`, no `asyncio` marker.
- [ ] The name is a sentence naming subject, verb and outcome.
- [ ] No docstring unless it records a why the name cannot carry.
- [ ] A class only to inherit contracts, or to group one scenario its docstring
      states.
- [ ] Rows come from `build_*` and `make_*`; no hardcoded IDs; the
      distinguishing value is at the call site.
- [ ] A value fixture is named for its value, a factory fixture is `make_*`, an
      autouse fixture is `_`-prefixed.
- [ ] `engine` and `session` come from the root conftest, redefined nowhere
      except a module whose own subject is the schema, the engine or the
      transaction boundary.
- [ ] No test writes a tier marker; `flow` is the only one applied by hand.
- [ ] Every double is hand-written, not a mock, and justified by one of the three
      reasons, with that reason written down unless it is plainly Discord.
- [ ] A new stand-in is named `Fake<Thing>`, never `Mock<Thing>`, unless it is
      named for what it does.
- [ ] `monkeypatch` touches process state only.
- [ ] A new repository tier has its contract; a deviation overrides one test with
      a reason, not the suite.
