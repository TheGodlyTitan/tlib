from __future__ import annotations
from typing import TYPE_CHECKING

from scrydex.api import ApiPath

from ..tables import FEATURE_COLUMNS, features_filter
from .entity_repository import fresh_filter
from .repository import Repository

if TYPE_CHECKING:
    from datetime import datetime
    from collections.abc import (
        Awaitable,
        Callable,
        Collection,
        Sequence,
    )
    import aiosqlite
    from scrydex.account import Feature
    from scrydex.lib import TCG


__all__ = (
    "CoverageRepository",
)


SCOPE = "tcg = ? AND resource = ? AND language = ? AND expansion_id = ?"


def scope_key(scope: str) -> tuple[str, str, str, str]:
    """Return the key of a collection's path."""
    path = ApiPath.parse(scope)
    return path.tcg, path.resource, path.language or "", path.id


class CoverageRepository(Repository):
    """Which collections were read whole, and with which features.

    A collection is named by its request path.

    Parameters
    ----------
    local : `bool`
        Whether nothing can be fetched. What is held is then all there is,
        so every collection counts as complete.
    """

    def __init__(
        self,
        connection: Callable[[], Awaitable[aiosqlite.Connection]],
        *,
        local: bool = False,
    ) -> None:
        super().__init__(connection)
        self._local = local

    async def is_complete(
        self, scope: str, held: int, *, features: Collection[Feature] = (),
    ) -> bool:
        """Return whether `held` rows are the whole collection.

        Parameters
        ----------
        held : `int`
            Rows held, whatever each one carries.
        features : `Collection[Feature]`
            What the plan must have served with the collection.
        """
        if self._local:
            return True
        return await self.scalar(
            f"SELECT count(*) FROM scrydex_coverage WHERE {SCOPE} "
            f"AND record_count <= ?{features_filter(features)}",
            (*scope_key(scope), held),
        ) > 0

    async def is_fresh(self, scope: str, max_age: float) -> bool:
        """Return whether it was read whole within `max_age` seconds."""
        return await self.scalar(
            f"SELECT count(*) FROM scrydex_coverage WHERE {SCOPE}"
            f"{fresh_filter(max_age, "synced_at")}",
            scope_key(scope),
        ) > 0

    async def upsert(
        self,
        scope:        str,
        record_count: int,
        synced_at:    datetime,
        *,
        features: Collection[Feature] = (),
    ) -> None:
        """Record that a collection was read whole.

        This replaces what was recorded before.

        Parameters
        ----------
        record_count : `int`
            Records the API said the collection holds.
        features : `Collection[Feature]`
            What every record of it is up to date in.
        """
        await self.execute(
            "INSERT OR REPLACE INTO scrydex_coverage (tcg, resource, "
            "language, expansion_id, record_count, synced_at, "
            f"{", ".join(FEATURE_COLUMNS.values())}) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                *scope_key(scope),
                record_count,
                synced_at.isoformat(),
                *(feature in features for feature in FEATURE_COLUMNS),
            ),
        )

    async def mark_stale(
        self,
        tcg:           TCG,
        expansion_ids: Sequence[str],
        features:      Collection[Feature],
    ) -> int:
        """Stop collections holding these expansions answering for `features`.

        That includes the game-wide ones, in every language.

        Returns
        -------
        `int`
            How many collections were marked.
        """
        columns = [
            column
            for feature, column in FEATURE_COLUMNS.items()
            if feature in features
        ]
        if not columns or not expansion_ids:
            return 0
        ids    = ", ".join("?" * len(expansion_ids))
        cursor = await self.execute(
            "UPDATE scrydex_coverage "
            f"SET {", ".join(f"{column} = 0" for column in columns)} "
            f"WHERE tcg = ? AND expansion_id IN ('', {ids})",
            (tcg.value, *expansion_ids),
        )
        return cursor.rowcount
