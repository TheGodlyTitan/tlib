"""The stored response bodies, keyed by canonical request URL."""
from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import datetime

from scrydex.api import StoredResponse

from .base import Repository

if TYPE_CHECKING:
    from collections.abc import (
        AsyncGenerator,
        Sequence,
    )

    import aiosqlite

    from scrydex.lib import TCG


__all__ = (
    "ResponseRepository",
)


KEYS_PER_DELETE = 500
"""How many request keys go into one ``DELETE ... IN (...)``.

Under SQLite's own parameter ceiling on every version the package
supports, so a prune of thousands of stored pages cannot fail on the
size of its own statement.
"""


class ResponseRepository(Repository):
    """Stored raw API responses, keyed by canonical request URL."""

    async def get(self, request_key: str) -> StoredResponse | None:
        """Return the response stored under this key.

        Parameters
        ----------
        request_key : `str`
            The path and canonical query the body answers for.

        Returns
        -------
        `StoredResponse` | `None`
            The stored response, or `None` if none is held.
        """
        row = await self.fetchone(
            "SELECT * FROM scrydex_responses WHERE request_key = ?",
            (request_key,),
        )
        if row is None:
            return None
        return StoredResponse(
            request_key = row["request_key"],
            path        = row["path"],
            params      = row["params"],
            api_version = row["api_version"],
            body        = row["body"],
            fetched_at  = datetime.fromisoformat(row["fetched_at"]),
        )

    async def upsert(self, response: StoredResponse) -> None:
        """Store a response, replacing any held under the same key.

        Parameters
        ----------
        response : `StoredResponse`
            The row to write.
        """
        await self.execute(
            """
            INSERT INTO scrydex_responses (
                request_key, path, params, api_version, body, fetched_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT (request_key) DO UPDATE SET
                path = excluded.path,
                params = excluded.params,
                api_version = excluded.api_version,
                body = excluded.body,
                fetched_at = excluded.fetched_at
            """,
            (
                response.request_key,
                response.path,
                response.params,
                response.api_version,
                response.body,
                response.fetched_at.isoformat(),
            ),
        )

    async def delete_path(self, path: str) -> None:
        """Drop every stored response for one request path.

        Every page of a collection shares one path, so this deletes a
        whole collection without composing its keys.

        Parameters
        ----------
        path : `str`
            The request path to clear.
        """
        await self.execute(
            "DELETE FROM scrydex_responses WHERE path = ?", (path,),
        )

    # A game is matched with `LIKE` on `TCG.value`, which is the
    # API's own path segment -- `onepiece`, never `one_piece`. That
    # matters because `LIKE` reads `_` as a single-character wildcard,
    # so a game whose value ever carries one wants `GLOB` here.

    async def totals(self) -> tuple[int, int]:
        """Return how many responses are stored, and how many bytes of
        body they hold.

        Returns
        -------
        `tuple[int, int]`
            The row count and the total body length in bytes.
        """
        row = await self.fetchone(
            "SELECT count(*) AS rows, "
            "coalesce(sum(length(body)), 0) AS bytes FROM scrydex_responses",
        )
        # An aggregate always answers, whatever the table holds.
        assert row is not None
        return row["rows"], row["bytes"]

    def stored(
        self,
        tcg:       TCG | None = None,
        *,
        with_body: bool = False,
    ) -> AsyncGenerator[aiosqlite.Row, None]:
        """Yield every stored response as key, path and body size,
        oldest first.

        Each row is read as it is yielded rather than collected first.
        The body itself is left out by default, the one body a caller
        goes on to need coming back through `get`.

        A streamed row leaves a cursor open for the length of the loop,
        so a caller that deletes collects its keys and deletes after it,
        under `contextlib.aclosing` so a `break` closes the cursor
        before the delete rather than at the next collection.

        Parameters
        ----------
        tcg : `TCG` | `None`
            One game's stored responses, or every one when `None`, the
            default.
        with_body : `bool`
            Carry ``params``, ``body`` and ``fetched_at`` along as well,
            which is everything `ScrydexResponse` needs. Defaults to
            `False`.

        Returns
        -------
        `AsyncGenerator[aiosqlite.Row, None]`
            Rows of ``request_key``, ``path`` and ``bytes``, plus the
            three columns above under `with_body`.
        """
        columns = "request_key, path, length(body) AS bytes"
        if with_body:
            columns += ", params, body, fetched_at"

        if tcg is None:
            return self.stream(
                f"SELECT {columns} FROM scrydex_responses "
                "ORDER BY fetched_at",
            )
        return self.stream(
            f"SELECT {columns} FROM scrydex_responses "
            "WHERE path LIKE ? ORDER BY fetched_at",
            (f"/{tcg.value}/%",),
        )

    async def delete_keys(self, keys: Sequence[str]) -> int:
        """Delete the named responses, and return how many went.

        Parameters
        ----------
        keys : `Sequence[str]`
            The request keys to delete, in batches of
            `KEYS_PER_DELETE`.

        Returns
        -------
        `int`
            How many rows were deleted.
        """
        deleted = 0
        for start in range(0, len(keys), KEYS_PER_DELETE):
            batch = keys[start:start + KEYS_PER_DELETE]
            cursor = await self.execute(
                "DELETE FROM scrydex_responses WHERE request_key IN "
                f"({", ".join("?" * len(batch))})",
                batch,
            )
            deleted += cursor.rowcount
        return deleted

    async def delete_tcg(self, tcg: TCG | None = None) -> int:
        """Delete one game's stored responses, and return how many
        went.

        Parameters
        ----------
        tcg : `TCG` | `None`
            The game to clear, or every game when `None`, the
            default.

        Returns
        -------
        `int`
            How many rows were deleted.
        """
        cursor = await self.execute(
            "DELETE FROM scrydex_responses WHERE path LIKE ?",
            (f"/{tcg.value}/%" if tcg else "%",),
        )
        return cursor.rowcount
