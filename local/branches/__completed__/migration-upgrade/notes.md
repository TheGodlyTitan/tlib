# v5 - Migrations Upgrade

## Summary

SDK release v5 replaces the single `storage/migrations.py` with a `storage/migrations/` subpackage. A database is now never left half-migrated: each schema step commits together with the version stamp that records it.

What it achieves:

- **Crash-safe upgrades.** A step that fails or is interrupted rolls back completely, and the file stays at the last step that finished.
- **One file per schema change**, in `migrations/steps/`, so the history reads as a list and adding a change touches one new file and one registry line.
- **A simpler open sequence.** Every step runs before the schema load, so the `before_schema` split is gone.
- **Safe with two processes.** Two processes opening the same file can't both run a step.
- **One error to catch.** Every way a migration can stop raises `StorageMigrationError`, which names the step and the versions involved.

## Why the old design had to change

The biggest problem was a hidden bug: schema changes committed on their own, so a failed upgrade could leave a file half-changed.

| Problem in `migrations.py` | Effect | Fixed by |
| --- | --- | --- |
| `Migration.run` claimed to "commit nothing", but Python's `sqlite3` only opens a transaction before `INSERT`, `UPDATE`, `DELETE` and `REPLACE`. A bare `ALTER` or `DROP` commits immediately. | A step that crashed partway (for example, step 4 after adding one of three columns) left the file half-migrated while it still showed the old version. | One explicit `BEGIN IMMEDIATE` transaction per step, with the stamp inside it |
| The version lived in a row of `scrydex_metadata`, a table the schema load creates. | The version could only be stamped after the schema load, never alongside the step that earned it. | `PRAGMA user_version`, stored in the file header |
| Steps were split by a `before_schema` flag into a pre-load phase and a post-load phase. | Two orders to reason about, and a rule that a refusing step must come before any mutating one. | All steps run before the schema load |
| Every step lived in one module that only grows. | Each new change made the file longer and its history harder to scan. | One module per step in `steps/` |
| Refusals and failures raised a plain `StorageError`. | A caller couldn't tell "this file can't be used by this release" from any other storage error. | `StorageMigrationError` |

The transaction behaviour was confirmed in testing: after an `ALTER TABLE … ADD COLUMN` with no transaction open, `in_transaction` was `False`, and a rollback did not remove the column.

## Package layout

The machinery sits at the top of `migrations/`, and the schema changes themselves sit one level down in `steps/`.

```text
scrydex/storage/migrations/
    __init__.py
    migration.py
    registry.py
    runner.py
    steps/
        __init__.py
        v001_reject_pre_json_entities.py
        v002_drop_pre_expansion_coverage.py
        v003_drop_pre_snapshot_listings.py
        v004_add_cards_includes_columns.py
        v005_drop_misspelled_response_indexes.py
```

| Module | Holds |
| --- | --- |
| `__init__.py` | The package docstring (how migrations work, how to add one) and the public exports |
| `migration.py` | The `Migration` dataclass (`version`, `name`, `apply`) and the `columns()` helper the steps use to inspect a table |
| `registry.py` | `MIGRATIONS`, the hand-written ordered list of steps; `SCHEMA_VERSION`, taken from the last one; and an import-time check that versions run 1, 2, 3 with no gaps or repeats |
| `runner.py` | `read_version()`, `pending()` and `upgrade()` |
| `steps/vNNN_*.py` | One schema change each: an `apply(conn)` function and a `MIGRATION` constant |

**Naming.** Step modules start with a letter (`v001_`) because a Python module name can't start with a digit: `from .steps import 1_reject...` is a `SyntaxError`. The numbers are zero-padded so the folder lists in order past nine steps.

**Registry.** Steps are listed by hand rather than discovered from the folder, so a frozen or zipped install finds the same steps as a source checkout. A test fails if a step file is missing from the list or its number doesn't match its version.

`Migration.run` is renamed `Migration.apply`.

## How an open works now

On every open, `upgrade()` brings the file up to date first, and only then does the schema load create whatever is missing.

```mermaid
flowchart TD
    open["Open the file"] --> read["Read user_version"]
    read --> newer{"Newer than<br>this release?"}
    newer -- yes --> refuse["Refuse the file<br>StorageMigrationError, step is None"]
    newer -- no --> begin
    subgraph loop["For each pending step"]
        begin["BEGIN IMMEDIATE"] --> apply["apply(conn)"]
        apply --> stamp["Stamp user_version"]
        stamp --> commit["COMMIT"]
        commit -- next step --> begin
    end
    apply -- raises --> rollback["Roll back the step<br>StorageMigrationError names the failed step"]
    loop -- all steps done --> schema["Load schema/<br>CREATE TABLE IF NOT EXISTS"]
    schema --> mirror["Mirror schema_version<br>into scrydex_metadata"]
```

A failed step rolls back only itself: the steps before it stay committed, and the file is left at the last one that finished.

1. **Read the version.** `upgrade()` reads `PRAGMA user_version`. It is 0 for a new file and for any file written before v5.
2. **Refuse newer files.** If the version is past `SCHEMA_VERSION`, `pending()` raises `StorageMigrationError` before anything is read or changed.
3. **Run each pending step in its own transaction.** `BEGIN IMMEDIATE`, read the version again, run `apply(conn)`, set `user_version` to the step's version, `COMMIT`.
4. **Load the schema.** `CREATE TABLE IF NOT EXISTS` creates whatever the file still lacks.
5. **Mirror the version** into `scrydex_metadata.schema_version`, for older releases.

**Why `user_version`.** It is an integer in the SQLite file header, so it can be read before any table exists. It rolls back with the transaction it was set in, which is what lets a step and its stamp commit together.

**Why `IMMEDIATE`.** It takes the write lock at `BEGIN`. If two processes open the same file, the second waits, then reads the version again inside its transaction and skips any step the first already ran.

`upgrade()` raises `RuntimeError` if the connection is already inside a transaction, because it needs to open one per step.

## StorageMigrationError

Every way a migration can stop raises one exception, `StorageMigrationError`, defined in `scrydex.errors` as a subclass of `StorageError`. Code that already catches `StorageError` keeps working.

It gets its own class because the failure is different from other storage errors. It happens only on open, it means this release can't use this file, and retrying won't help. The fix is to upgrade scrydex, run `reindex`, or point `storage.db_path` at a different file.

The details are attributes rather than separate subclasses:

| Attribute | Type | Meaning |
| --- | --- | --- |
| `at` | `int` | The version the file was stamped at when the upgrade stopped. Steps before `step` stay committed. |
| `target` | `int` | The version this release migrates to (`SCHEMA_VERSION`). |
| `step` | `Migration` or `None` | The step that refused or failed, or `None` if the file was refused before any step ran. |

| Case | Raised by | `step` | `__cause__` |
| --- | --- | --- | --- |
| The file was written by a newer release | `pending()` | `None` | none |
| A step refuses the file on purpose (v001, pre-JSON tables) | The step raises `StorageError`; `upgrade()` wraps it | That step | The step's `StorageError` |
| A step crashes (an `aiosqlite.OperationalError` or a bug) | `upgrade()` wraps it | That step | The original exception |

Cancellation and `KeyboardInterrupt` are rolled back but not wrapped, so an `asyncio` cancel still behaves like a cancel.

The class lives in `scrydex.errors`, not a `storage/errors.py`, so the whole exception hierarchy stays in one module with one import path. Its `Migration` annotation is imported under `TYPE_CHECKING` to avoid a circular import.

## Existing databases

Files already in use need no manual step: they move to the new ledger on their first open under v5.

- **Files written before v5** have `user_version` 0, so they run steps 1 to 5 once more. All five check the file before changing anything, so on an up-to-date file they change nothing, and the file is stamped at 5.
- **New files** run all five steps as no-ops (there are no tables yet), are stamped at 5, and then the schema load creates every table at the latest shape.
- **Older releases opening a v5 file.** Older releases still read `scrydex_metadata.schema_version` to detect a file from a newer release. `StorageManager` must keep writing that row after the schema load. If it stopped, an older SDK could open a newer file without noticing.

There are still no down-migrations. The entity tables are derived from the stored response bodies, so the recovery path for a bad migration is `StorageManager.reindex`, which costs no credits.

## Adding a schema change

A new schema change is one new file, one registry line and the matching change to `schema/`. `SCHEMA_VERSION` updates on its own.

1. Write `steps/vNNN_<what_it_does>.py`, numbered one past the last step, with an `apply(conn)` function and `MIGRATION = Migration(N, "<what it does>", apply)`.
2. Add `vNNN_<what_it_does>.MIGRATION` to the end of `MIGRATIONS` in `registry.py`.
3. Change `schema/` to the new shape.
4. Add a test that builds the old shape, runs `upgrade()`, and checks the new one.

Rules a step must follow:

- **Don't begin or commit.** The runner opens the transaction and commits it with the stamp.
- **Allow for missing tables.** Steps run before the schema load, and a new file has no tables. Use `columns()`, which returns an empty set for a table that doesn't exist, and skip when there's nothing to change.
- **Create what you fill.** A step that fills a table the schema adds must create that table itself.
- **Refuse with `StorageError`.** To reject a file, raise `StorageError` with a message that tells the user what to do. The runner wraps it as `StorageMigrationError`.
- **Only interpolate SDK-written names.** `columns()` and the steps build SQL from table names with f-strings, so those names must never come from outside the SDK.

## Integration checklist

The subpackage is written and tested. These changes outside it are still needed to finish v5:

- [ ] Delete `storage/migrations.py`. A module and a package with the same name can't both exist.
- [ ] Add `StorageMigrationError` to `scrydex/errors.py`, with its `Migration` import under `TYPE_CHECKING`, and export it from `__all__` (and the top-level package if errors are listed there).
- [ ] In `StorageManager`'s open, call `await migrations.upgrade(conn)` before the schema load, with no transaction open.
- [ ] After the schema load, keep writing `scrydex_metadata.schema_version = SCHEMA_VERSION` for older releases.
- [ ] Remove the old version stamping and the `before_schema` split from `StorageManager`.
- [ ] Add `tests/test_migrations.py` to the suite.

`tests/test_migrations.py` has 7 tests, all passing:

- Every `steps/vNNN_*` module is registered under its own number.
- A new file is stamped at `SCHEMA_VERSION` without creating any table, and a second open does nothing.
- v004 adds the three `includes_*` columns to an old cards table, and existing rows get 0.
- A pre-JSON file is refused with `StorageMigrationError` naming step 1 and is left at version 0.
- A file from a newer release is refused with `step` set to `None`.
- A step that fails halfway rolls back both its table and its stamp, and the error chains the original exception.
- `StorageMigrationError` is a subclass of `StorageError`.