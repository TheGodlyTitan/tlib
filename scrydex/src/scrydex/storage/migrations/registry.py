"""The ordered list of every schema change, and the version it adds up to."""
from __future__ import annotations

from .migration import Migration
from .steps import (
    v005_drop_misspelled_response_indexes,
    v007_rename_coverage_domain_to_tcg,
    v002_drop_pre_expansion_coverage,
    v006_add_metadata_schema_version,
    v004_add_cards_includes_columns,
    v003_drop_pre_snapshot_listings,
    v001_reject_pre_json_entities,
)


__all__ = (
    "SCHEMA_VERSION",
    "MIGRATIONS",
)


MIGRATIONS: tuple[Migration, ...] = (
    v001_reject_pre_json_entities.MIGRATION,
    v002_drop_pre_expansion_coverage.MIGRATION,
    v003_drop_pre_snapshot_listings.MIGRATION,
    v004_add_cards_includes_columns.MIGRATION,
    v005_drop_misspelled_response_indexes.MIGRATION,
    v006_add_metadata_schema_version.MIGRATION,
    v007_rename_coverage_domain_to_tcg.MIGRATION,
)
"""Every schema change so far, oldest first.

The explicit list keeps registration identical in source checkouts,
frozen applications and zipped installations.
"""

# Version checks must run even with python -O.
for position, step in enumerate(MIGRATIONS, start=1):
    if step.version != position:
        raise RuntimeError(
            f"migration {step.name!r} is version {step.version} at "
            f"position {position}; versions must run 1, 2, 3, ... "
            f"with no gaps or repeats",
        )
del position, step

SCHEMA_VERSION = MIGRATIONS[-1].version
"""The schema generation stamped on a fully migrated file."""
