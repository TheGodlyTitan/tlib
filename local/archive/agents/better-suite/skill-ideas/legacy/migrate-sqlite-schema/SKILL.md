---
name: migrate-sqlite-schema
description: Implement a SQLite schema change in a Python application with bootstrap DDL, an ordered migration registry and version stamps.
---

# Migrate a SQLite schema

Read the database open sequence first. Locate the version source, pending-step selection, transaction owner and when bootstrap SQL runs. Inspect the latest registered migration and its fixtures. Work on temporary databases.

1. Specify the target columns, keys, indexes, defaults and meaning of existing rows. Update bootstrap DDL. Check which changes it can apply to existing tables. A guarded table creation cannot add a column to an existing table.
2. When an upgrade is needed, append the next contiguous version in the registry and follow the step module convention. Preserve released steps. If upgrades precede bootstrap, version zero may describe an empty database or a legacy file. Inspect table or column metadata to distinguish them.
3. Use the runner's connection and transaction. Keep schema changes and the version stamp atomic. Avoid independent commits and helpers that implicitly commit. Leave lock acquisition, the version recheck under the lock and exception wrapping to the runner.
4. Choose a backfill justified by old data. For a new presence flag, inspect whether the original payload still distinguishes absence from emptiness. If evidence was discarded, avoid claiming coverage. Surface any required data loss before implementing a destructive conversion.

## Prove convergence

Create one empty file and one populated file from the previous schema. Open both through the normal startup path. Compare column metadata, indexes and key constraints, then read and update a representative row through the repository. Reopen both and confirm no pending work.

For a rename, verify the old column is gone and uniqueness still holds. Include an unversioned fixture if supported. Inject a failure after a change but before stamping and verify the failed step rolled back while earlier committed steps survived. A future version should be refused without mutation.
