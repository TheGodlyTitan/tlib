"""Which collections have been swept whole, and under which features."""
from __future__ import annotations
from typing import TYPE_CHECKING

from scrydex.account import Feature
from scrydex.api import path_parts

from .base import (
    fresh_filter,
    Repository,
)

if TYPE_CHECKING:
    from datetime import datetime
    from collections.abc import (
        Collection,
        Awaitable,
        Callable,
        Sequence,
    )

    import aiosqlite

    from scrydex.lib import TCG


__all__ = (
    "COVERAGE_FLAGS",
    "CoverageRepository",
)


COVERAGE_FLAGS = (
    (Feature.RAW_PRICES,    "has_raw_prices"),
    (Feature.GRADED_PRICES, "has_graded_prices"),
    (Feature.POP_REPORTS,   "has_pop_reports"),
)
"""The three features a coverage row records, and the column each is in.

Interpolated into SQL below, which is safe only while they are these
constants: nothing a caller names reaches a column name.
"""


class CoverageRepository(Repository):
    """How many records the API says a collection holds, and which
    priced features the sweep that read that count was served.

    Keyed by game, resource and expansion rather than by the
    collection's request path, so a caller holding an expansion ID can
    ask about it directly. The expansion is `""` for a collection that
    spans the game.

    The three ``has_*`` flags are recorded rather than derived, and have
    to be: a card nobody has graded carries no graded prices on any
    plan, so counting the rows that carry them can never reach the
    collection's size and a read wanting graded prices would re-sweep
    for ever. The flag says what the plan served when the sweep ran.
    Everything else is derived, the caller counting the rows it holds
    and comparing.

    Parameters
    ----------
    connection : `Callable[[], Awaitable[aiosqlite.Connection]]`
        The connection opener, as `Repository` takes it.
    local : `bool`
        Whether this database is all there will ever be, which it is for
        a client with no API session. Then every collection it holds is
        as complete as it will ever be, and `is_complete` says so.
        Defaults to `False`.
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
    ) -> bool:
        """Return whether `held` rows is every record the API has for
        this scope, carrying everything `features` names.

        Parameters
        ----------
        scope : `str`
            The collection's request path, decomposed into the game,
            resource and expansion the row is keyed by.
        held : `int`
            How many rows the caller holds for the scope, counted
            without regard to what they carry: a feature is answered by
            the row's flag and not by the count.
        features : `Collection[Feature]`
            What the caller needs every record to carry. A collection
            swept under a plan that served none of them is not held in
            the shape asked for. Defaults to none.

        Returns
        -------
        `bool`
            Whether the scope is held whole. `False` for a scope that
            was never swept, which is what sends the caller to the API.
            Always `True` under `local`, however little is held.
        """
        if self._local:
            return True

        tcg, resource, expansion_id = path_parts(scope)
        row = await self.fetchone(
            "SELECT record_count, has_raw_prices, has_graded_prices, "
            "has_pop_reports FROM scrydex_coverage "
            "WHERE tcg = ? AND resource = ? AND expansion_id = ?",
            (tcg, resource, expansion_id),
        )
        if row is None or held < row["record_count"]:
            return False

        return all(
            row[column]
            for feature, column in COVERAGE_FLAGS
            if feature in features
        )

    async def is_fresh(self, scope: str, max_age: float) -> bool:
        """Return whether this scope was swept within `max_age` seconds.

        Only the age is asked, where `is_complete` asks the count as
        well: a sweep writes this row only once it has held the whole
        collection, so the row existing is itself the claim that it was
        whole when written. The `local` flag is not consulted, a client
        with no API session refusing a sync outright.

        Parameters
        ----------
        scope : `str`
            The collection's request path.
        max_age : `float`
            How many seconds old the sweep may be and still count.

        Returns
        -------
        `bool`
            Whether a young enough sweep is recorded. `False` for a
            scope that was never swept, so a set the database does not
            hold yet is always fetched.

        Notes
        -----
        A prune can delete entity rows and leave coverage in place.
        A sync skips that set while the coverage row is fresh.
        """
        tcg, resource, expansion_id = path_parts(scope)
        return await self.count(
            "SELECT COUNT(*) FROM scrydex_coverage "
            "WHERE tcg = ? AND resource = ? AND expansion_id = ?"
            + fresh_filter(max_age, "synced_at"),
            (tcg, resource, expansion_id),
        ) > 0

    async def upsert(
        self,
        scope:        str,
        record_count: int,
        synced_at:    datetime,
        *,
        features: Collection[Feature] = (),
    ) -> None:
        """Record that a sweep of `scope` held every one of its records.

        Transactions belong to the caller.

        Parameters
        ----------
        scope : `str`
            The collection's request path.
        record_count : `int`
            How many records the API said the collection holds.
        synced_at : `datetime`
            When the sweep ran.
        features : `Collection[Feature]`
            What the sweep was served. The flags accumulate rather than
            replace, one request carrying every ``include`` the endpoint
            has, so a later sweep asking for less takes nothing away.
            `mark_stale` is what clears one. Defaults to none.
        """
        set_flags = ", ".join(
            f"{column} = max(excluded.{column}, scrydex_coverage.{column})"
            for _, column in COVERAGE_FLAGS
        )
        tcg, resource, expansion_id = path_parts(scope)

        await self.execute(
            f"""
            INSERT INTO scrydex_coverage (
                tcg, resource, expansion_id, record_count, synced_at,
                has_raw_prices, has_graded_prices, has_pop_reports
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT (tcg, resource, expansion_id) DO UPDATE SET
                record_count = excluded.record_count,
                synced_at = excluded.synced_at,
                {set_flags}
            """,
            (
                tcg,
                resource,
                expansion_id,
                record_count,
                synced_at.isoformat(),
                *(feature in features for feature, _ in COVERAGE_FLAGS),
            ),
        )

    async def mark_stale(
        self,
        tcg:           TCG,
        expansion_ids: Sequence[str],
        *,
        features: Collection[Feature] = (),
    ) -> int:
        """Clear one feature's flag on every collection of this game
        the named expansions are part of.

        Preserve record counts so that reads can still use the collection
        for unaffected features. Game-wide collections contain the named
        expansions and have their flags cleared too.

        Transactions belong to the caller.

        Parameters
        ----------
        tcg : `TCG`
            The game whose collections to clear.
        expansion_ids : `Sequence[str]`
            The expansions that changed. Empty clears nothing.
        features : `Collection[Feature]`
            Which flags to clear. Defaults to none, which clears
            nothing.

        Returns
        -------
        `int`
            How many rows were touched. `0` without touching the file
            when either argument is empty.
        """
        columns = [
            column
            for feature, column in COVERAGE_FLAGS
            if feature in features
        ]
        if not columns or not expansion_ids:
            return 0

        # Interpolated because SQLite takes no parameter in the place of
        # a column name, and these are the three constants above rather
        # than anything a caller names. The IDs themselves are bound.
        assignments  = ", ".join(f"{column} = 0" for column in columns)
        placeholders = ", ".join("?" for _ in expansion_ids)

        cursor = await self.execute(
            f"UPDATE scrydex_coverage SET {assignments} "
            f"WHERE tcg = ? AND ("
            f"    expansion_id IN ({placeholders}) OR expansion_id = ''"
            f")",
            (tcg.value, *expansion_ids),
        )
        return cursor.rowcount
