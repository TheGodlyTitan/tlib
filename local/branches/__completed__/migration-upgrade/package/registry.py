"""The ordered list of every schema change, and the version it adds up to."""
from __future__ import annotations

from .migration import Migration
from .steps import (
    v001_reject_pre_json_entities,
    v002_drop_pre_expansion_coverage,
    v003_drop_pre_snapshot_listings,
    v004_add_cards_includes_columns,
    v005_drop_misspelled_response_indexes,
)


__all__ = (
    "MIGRATIONS",
    "SCHEMA_VERSION",
)


MIGRATIONS: tuple[Migration, ...] = (
    v001_reject_pre_json_entities.MIGRATION,
    v002_drop_pre_expansion_coverage.MIGRATION,
    v003_drop_pre_snapshot_listings.MIGRATION,
    v004_add_cards_includes_columns.MIGRATION,
    v005_drop_misspelled_response_indexes.MIGRATION,
)
"""Every schema change so far, oldest first.

Listed by hand rather than discovered from the folder, so a frozen or
zipped install finds the same steps as a source checkout. The test suite
checks that every ``steps/vNNN_*`` module is listed here.
"""

# An explicit raise rather than an assert, so ``python -O`` keeps it.
for position, step in enumerate(MIGRATIONS, start=1):
    if step.version != position:
        raise RuntimeError(
            f"migration {step.name!r} is version {step.version} at "
            f"position {position}; versions must run 1, 2, 3, ... "
            f"with no gaps or repeats"
        )
del position, step

SCHEMA_VERSION = MIGRATIONS[-1].version
"""The generation ``schema/`` describes, and what a migrated file is
stamped at."""