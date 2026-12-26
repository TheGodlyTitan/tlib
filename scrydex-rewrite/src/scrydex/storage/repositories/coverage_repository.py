from __future__ import annotations
from typing import TYPE_CHECKING
import math

from scrydex.api import ApiPath
from scrydex.storage import FEATURE_COLUMNS, features_filter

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


def keep_newer(date: str, *others: str) -> str:
    """Return the clause that replaces a row unless its `date` is later."""
    values = ", ".join(f"{name} = excluded.{name}" for name in (date, *others))
    return (
        "ON CONFLICT (tcg, resource, language, expansion_id) "
        f"DO UPDATE SET {values} WHERE excluded.{date} >= {date}"
    )


class CoverageRepository(Repository):
    """Which collections were read, and which are held whole.

    A record that cannot be a row leaves its collection read and not held.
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
        self,
        scope: str,
        held:  int,
        *,
        features: Collection[Feature] = (),
        max_age:  float = math.inf,
    ) -> bool:
        """Return whether `held` rows are the whole collection.

        Parameters
        ----------
        held : `int`
            Rows held, whatever each one carries.
        features : `Collection[Feature]`
            What the plan must have served with the collection.
        max_age : `float`
            Seconds since the collection was read whole.
        """
        if self._local:
            return True
        return await self.scalar(
            f"SELECT count(*) FROM scrydex_coverage WHERE {SCOPE} "
            f"AND record_count <= ?{features_filter(features)}"
            f"{fresh_filter(max_age, "synced_at")}",
            (*scope_key(scope), held),
        ) > 0

    async def is_fresh(self, scope: str, max_age: float) -> bool:
        """Return whether it was held whole within `max_age` seconds."""
        return await self.scalar(
            f"SELECT count(*) FROM scrydex_coverage WHERE {SCOPE}"
            f"{fresh_filter(max_age, "synced_at")}",
            scope_key(scope),
        ) > 0

    async def was_read(self, scope: str, max_age: float) -> bool:
        """Return whether every page was read within `max_age` seconds."""
        return await self.scalar(
            f"SELECT count(*) FROM scrydex_reads WHERE {SCOPE}"
            f"{fresh_filter(max_age, "read_at")}",
            scope_key(scope),
        ) > 0

    async def note_read(self, scope: str, read_at: datetime) -> None:
        """Record that every page was read, unless a later reading is."""
        await self.execute(
            "INSERT INTO scrydex_reads (tcg, resource, language, "
            "expansion_id, read_at) VALUES (?, ?, ?, ?, ?) "
            f"{keep_newer("read_at")}",
            (*scope_key(scope), read_at.isoformat()),
        )

    async def upsert(
        self,
        scope:        str,
        record_count: int,
        synced_at:    datetime,
        *,
        features: Collection[Feature] = (),
    ) -> None:
        """Record that a collection was read whole.

        This replaces what was recorded before, unless that is of a later
        reading.

        Parameters
        ----------
        record_count : `int`
            Records the API said the collection holds.
        features : `Collection[Feature]`
            What every record of it is up to date in.
        """
        columns = FEATURE_COLUMNS.values()
        await self.execute(
            "INSERT INTO scrydex_coverage (tcg, resource, language, "
            f"expansion_id, record_count, synced_at, {", ".join(columns)}) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) "
            f"{keep_newer("synced_at", "record_count", *columns)}",
            (
                *scope_key(scope),
                record_count,
                synced_at.isoformat(),
                *(feature in features for feature in FEATURE_COLUMNS),
            ),
        )

    async def forget(self, scope: str, seen_at: datetime) -> None:
        """Record that a collection is not held whole.

        Parameters
        ----------
        seen_at : `datetime`
            When that was seen. What was recorded later stays.
        """
        await self.execute(
            f"DELETE FROM scrydex_coverage WHERE {SCOPE} AND synced_at <= ?",
            (*scope_key(scope), seen_at.isoformat()),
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
