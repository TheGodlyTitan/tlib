# v5 - Migration Baseline

## Problem

Migrations from pre-release development are piling up in the SDK. scrydex.py is still private and unreleased, so no end user depends on the database schema yet. Once the SDK is public, that changes: every schema change must keep existing users' databases working.

Changes to the database should stay minimal after release, but a perfect schema can't be guaranteed, so migrations will still be needed in the future.

## Decision

### Squash at release

- At release, all pre-release migrations are replaced by a single `0001_initial.sql` that **is** the release schema.
- Anyone running a pre-release build deletes their database and resyncs.
- After release, migrations are only ever added as new numbered files (`0002`, `0003`, …) and are never edited once shipped.

### Migrations ship inside the SDK

Migrations stay inside the package. They cost a few KB of `.sql` files and a single `PRAGMA user_version` read when the database opens. Moving them out of the SDK would create a worse problem: a user upgrades the SDK, skips the separate migration step, and new code runs against an old schema.

### Forward only

Migrations only upgrade. There are no `downgrade()` methods. See [Rejected: downgrades](#rejected-downgrades).

### Schema version is separate from SDK version

The schema version is a plain integer stored in `PRAGMA user_version`. Most SDK releases won't change the schema, so the two version numbers aren't tied together. The changelog records which SDK release introduced each schema version.

### SQL by default, Python for data logic

Migrations are written in **SQL** unless they need logic SQL can't express cleanly. Most migrations are expected to be `.sql`, with the occasional `.py`.

| Use | For |
|---|---|
| `NNNN_name.sql` | Schema changes: `CREATE TABLE`, `ALTER TABLE ... ADD COLUMN`, indexes, triggers, table rebuilds, simple `UPDATE` fixes. |
| `NNNN_name.py` | Data changes that need real logic: reshaping JSON in a column, splitting a field with parsing rules, filling a new column with values computed in Python, anything needing loops, lookup tables or complex conditions. |

Why SQL by default:

- **It's frozen in time.** A `.sql` file behaves the same forever. A Python migration that imports SDK code changes behaviour when that code changes, and breaks for anyone upgrading from an old version.
- **It's what a diff tool generates.** Output from Atlas or sqldef drops straight into a `.sql` file.
- **It's easy to review.** It shows exactly what will happen to an end user's database.

Rules for Python migrations:

- **Never import from the SDK.** No models, no enums, no helpers. Copy any values you need (e.g. enum members) into the migration as literals.
- **Use only the `conn` passed to `upgrade(conn)`.** The runner owns the transaction, so a migration never commits, rolls back or opens its own connection.
- **Standard library only.** Migrations run on end users' machines.
- **Keep each one small and limited to the data change.** A change that needs both a schema change and a data change is split into two files, e.g. `0004_add_rarity_code.sql` then `0005_backfill_rarity_code.py`.

If Python migrations start becoming common, that's a sign the schema is changing too much after release.

## API

### Automatic (default)

```python
from scrydex.config import StorageConfig

StorageConfig(db_path="...", auto_migrate=True)  # default
```

When the database opens, any pending migrations are applied automatically, after a backup of the database file (`scrydex.db.v{N}.bak`). End users never have to know migrations exist.

### Manual

```python
from scrydex.config import StorageConfig
from scrydex.storage import migrate

StorageConfig(db_path="...", auto_migrate=False)

migrate(db_path)  # always migrates to the latest schema
```

For users who want control, e.g. to take their own backup first or to migrate in a deploy step. `migrate()` takes no target version: the latest version is the only one an end user needs. Tests that need a specific version use an internal function.

### Guarantees

| Database state | Behaviour |
|---|---|
| Up to date | Opens normally. |
| Behind, `auto_migrate=True` | Backed up, migrated, then opened. |
| Behind, `auto_migrate=False` | **Refuses to open.** Raises an error pointing to `migrate()`. New code never runs against an old schema. |
| Newer than the SDK (SDK was downgraded) | **Refuses to open.** Raises an error naming the backup file to restore. |
| Migration fails | Rolled back. The database stays at the last good version and the error names the failing migration. |

## Rejected options

### Rejected: separate migration package or script

Leaving migrations out of the SDK install would save almost nothing, and it would allow the new SDK to run against an old, unmigrated schema.

### Rejected: downgrades

Downgrades were considered (an `upgrade()` and `downgrade()` pair per migration, letting end users step the schema back down) and rejected because:

- **They lose data.** Undoing a migration that added a column has to drop the column and its data.
- **They go untested.** Down migrations are almost never exercised, so the first real run would be on an end user's machine.
- **Restoring the backup is simpler and safer.** The pre-migration backup is the exact database the older SDK expects. The "database is newer than this SDK" error tells the user where it is.

### Rejected: `version` parameter on `migrate()`

`migrate(db_path, version: SchemaVersion)` would only matter for downgrades or tests, and neither belongs in the public API.

## Data recovery

The local database holds **no user-created data**. Everything in it (cards, expansions, prices, coverage) comes from the API, so deleting the database and resyncing is always possible.

**Resyncing is a last resort, not a plan.** It costs the end user API credits and time (MTG alone is 60,000+ cards), and it throws away data whose prices were fetched in the past and can't be fetched again. Every safeguard below exists so that a resync never has to happen.

### Safeguards, in order

1. **Tested upgrade paths.** CI builds a database at every released schema version and upgrades it to the latest. The resulting schema must match a fresh build exactly (compare `sqlite_master`). A migration that only works on a fresh database, or only on an old one, fails CI before it ships.
2. **Fixture databases.** Each release keeps a small sample database at its schema version, with realistic rows, so migrations are tested against data and not just empty tables.
3. **Atomic migrations.** Each migration runs in one transaction with its version bump. A failure rolls back to the last good version. It never leaves a half-migrated database.
4. **Backup before every upgrade.** Taken whether `auto_migrate` is on or the user calls `migrate()` themselves. Restoring the backup is the recovery path for a failed migration and for an SDK downgrade.
5. **Refuse, don't guess.** The SDK never runs against a schema it doesn't match (see [Guarantees](#guarantees)).

### Only then: resync

If a migration fails **and** the backup can't be restored, the error message explains that the database can be deleted and rebuilt with a resync, and what that will cost. The SDK never deletes or resyncs on its own.