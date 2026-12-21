"""Every schema change since the first release, one module each, run once.

``schema/`` describes the latest shape, and is loaded with ``CREATE TABLE
IF NOT EXISTS``, which leaves an existing table alone. So a file written
by an older release is first brought up to that shape here, and only
then is the schema loaded:

1. `upgrade` runs the steps the file has not run, in order.
2. The schema load creates whatever the file still lacks.

Every step runs before the schema load and sees the file's real old
shape. A step therefore has to allow for a table that is not there yet
(a new file has none), and a step that fills a table the schema adds
creates that table itself.

The ledger is SQLite's own ``PRAGMA user_version``: an integer in the
file's header, readable before any table exists, and rolled back with
the transaction it was set in. Each step is stamped in the same
transaction as its changes.

There are no down-migrations. The entity tables are derived from the
stored bodies, so the recovery path for a bad migration is
`StorageManager.reindex`, which costs no credits.

A file that cannot be brought up to date raises `StorageMigrationError`
from `upgrade`, naming the step that stopped it.

Adding a schema change
----------------------
1. Write ``steps/vNNN_<what_it_does>.py``, numbered one past the last,
   holding one `Migration` as ``MIGRATION``.
2. List it at the end of `registry.MIGRATIONS`.
3. Change ``schema/`` to the new shape. `SCHEMA_VERSION` follows on its
   own.
"""
from .migration import (
    Migration,
    columns,
)
from .registry import (
    SCHEMA_VERSION,
    MIGRATIONS,
)
from .runner import (
    read_version,
    pending,
    upgrade,
)


__all__ = (
    "SCHEMA_VERSION",
    "read_version",
    "MIGRATIONS",
    "Migration",
    "columns",
    "pending",
    "upgrade",
)
