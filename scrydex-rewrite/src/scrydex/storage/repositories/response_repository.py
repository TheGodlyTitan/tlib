from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import datetime
import json

from scrydex.api import StoredResponse

from .repository import Repository

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, Iterable, Sequence
    import aiosqlite
    from scrydex.lib import TCG


__all__ = (
    "ResponseRepository",
)


KEYS_PER_DELETE = 500
"""Keys deleted by one statement. SQLite limits how many it can bind."""

BODY_BYTES = "length(CAST(body AS BLOB))"
"""The length of a body in bytes. ``length(body)`` counts characters."""


class ResponseRepository(Repository):
    """Stored response bodies, keyed by the request they answer."""

    async def get(self, request_key: str) -> StoredResponse | None:
        """Return the response stored under a key, or `None`."""
        row = await self.fetchone(
            "SELECT * FROM scrydex_responses WHERE request_key = ?",
            (request_key,),
        )
        return None if row is None else self.decode(row)

    @staticmethod
    def decode(row: aiosqlite.Row) -> StoredResponse:
        """Return a whole row as a stored response."""
        return StoredResponse(
            request_key = row["request_key"],
            path        = row["path"],
            params      = row["params"],
            api_version = row["api_version"],
            body        = row["body"],
            fetched_at  = datetime.fromisoformat(row["fetched_at"]),
        )

    async def upsert(self, response: StoredResponse) -> None:
        """Store a response, replacing any held under its key."""
        await self.execute(
            "INSERT OR REPLACE INTO scrydex_responses "
            "(request_key, path, params, api_version, body, fetched_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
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
        """Delete every response of one path, which is every page of it."""
        await self.execute(
            "DELETE FROM scrydex_responses WHERE path = ?", (path,),
        )

    async def totals(self) -> tuple[int, int]:
        """Return how many responses are stored, and their body bytes."""
        row = await self.fetchone(
            f"SELECT count(*), coalesce(sum({BODY_BYTES}), 0) "
            "FROM scrydex_responses",
        )
        assert row is not None
        return row[0], row[1]

    def sizes(self) -> AsyncGenerator[aiosqlite.Row, None]:
        """Yield each ``request_key``, ``path`` and ``bytes``, oldest first."""
        return self.stream(
            f"SELECT request_key, path, {BODY_BYTES} AS bytes "
            "FROM scrydex_responses ORDER BY fetched_at",
        )

    async def keys(self, tcg: TCG | None = None) -> list[str]:
        """Return the keys of one game, or of all, oldest first."""
        rows = await self.fetchall(
            "SELECT request_key FROM scrydex_responses WHERE path GLOB ? "
            "ORDER BY fetched_at",
            (f"/{tcg.value}/*" if tcg else "*",),
        )
        return [row["request_key"] for row in rows]

    async def of_keys(self, keys: Iterable[str]) -> list[StoredResponse]:
        """Return the responses still stored under these keys, oldest first."""
        rows = await self.fetchall(
            "SELECT * FROM scrydex_responses "
            "WHERE request_key IN (SELECT value FROM json_each(?)) "
            "ORDER BY fetched_at",
            (json.dumps(list(keys)),),
        )
        return [self.decode(row) for row in rows]

    async def delete_keys(self, keys: Sequence[str]) -> int:
        """Delete the named responses, and return how many there were."""
        deleted = 0
        for start in range(0, len(keys), KEYS_PER_DELETE):
            batch  = keys[start:start + KEYS_PER_DELETE]
            cursor = await self.execute(
                "DELETE FROM scrydex_responses WHERE request_key IN "
                f"({", ".join("?" * len(batch))})",
                batch,
            )
            deleted += cursor.rowcount
        return deleted

    async def delete_game(self, tcg: TCG | None = None) -> int:
        """Delete one game's responses, or all, and return how many."""
        cursor = await self.execute(
            "DELETE FROM scrydex_responses WHERE path GLOB ?",
            (f"/{tcg.value}/*" if tcg else "*",),
        )
        return cursor.rowcount
