"""The expansion table of a game, which every other table hangs off.

What differs between games is the model a row validates into and the
prefix its table is named with, both of which the caller constructing
one passes in. The queries and the freshness filter do not.

An expansion is rarely requested on its own: a card and a product each
carry their whole expansion, so `CardRepository` and `ProductRepository`
each hold one of these and write the expansion row alongside their own.
On the games whose API serves no usable expansion collection that is the
only way an expansion is ever stored.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
import json
import math

from scrydex.models import ExpansionEntity
from scrydex.utils import validate_model

from .base import (
    fresh_filter,
    Repository,
)

if TYPE_CHECKING:
    from typing import Any
    from collections.abc import (
        Awaitable,
        Callable,
        Sequence,
    )

    import aiosqlite


__all__ = (
    "ExpansionRepository",
)


class ExpansionRepository[ExpansionT: ExpansionEntity](Repository):
    """A game's expansions, read and written through one object.

    One row per expansion, the whole payload in ``data`` and no scalar
    column promoted: the primary key is the set code and every query
    here filters or orders on it alone. A field the SDK has not learned
    yet is kept rather than dropped.

    `upsert_expansion` takes the payload and the ``get_*`` methods
    validate on the way out, so what comes back is what the API sent. A
    payload must carry the ``fetched_at`` that `ScrydexResponse.stamp`
    puts on it.

    Transactions belong to the caller.

    Parameters
    ----------
    connection : `Callable[[], Awaitable[aiosqlite.Connection]]`
        The opener every query runs against.
    prefix : `str`
        What this game's tables are named with, such as
        ``scrydex_lorcana``. Composed from `TCG.package` and never a
        caller's string: it reaches SQL by f-string, SQLite taking no
        parameter in place of a table name.
    model : `type[ExpansionT]` | `None`
        The model every row validates into. `None`, the default, is a
        write-only repository, such as the one a rebuild runs on: the
        ``get_*`` methods then raise `AttributeError` rather than
        returning something unvalidated.
    ttl : `float`
        How many seconds a stored row stays valid. Defaults to
        infinity.
    """

    expansion_model: type[ExpansionT]
    """The game's expansion model, which every expansion row validates
    into."""

    def __init__(
        self,
        connection: Callable[[], Awaitable[aiosqlite.Connection]],
        prefix:     str,
        model:      type[ExpansionT] | None = None,
        ttl:        float = math.inf,
    ) -> None:
        super().__init__(connection, ttl)
        self.table_prefix = prefix
        if model is not None:
            self.expansion_model = model

    async def upsert_expansion(self, payload: dict[str, Any]) -> None:
        """Store an expansion, replacing any row under the same id.

        Transactions belong to the caller.

        Parameters
        ----------
        payload : `dict[str, Any]`
            The expansion payload, carrying the ``fetched_at`` that
            `ScrydexResponse.stamp` puts on it.
        """
        await self.execute(
            f"""
            INSERT INTO {self.table_prefix}_expansions (id, data, fetched_at)
            VALUES (?, ?, ?)
            ON CONFLICT (id) DO UPDATE SET
                data = excluded.data,
                fetched_at = excluded.fetched_at
            """,
            (payload["id"], json.dumps(payload), payload["fetched_at"]),
        )

    async def get_expansion(self, id: str) -> ExpansionT | None:
        """Return one expansion from the database.

        Parameters
        ----------
        id : `str`
            The expansion's unique identifier.

        Returns
        -------
        `ExpansionT` | `None`
            The expansion, or `None` if no row satisfies the read.

        Raises
        ------
        `ModelValidationError`
            If the stored payload fails model validation.
        """
        row = await self.fetchone(
            f"SELECT data FROM {self.table_prefix}_expansions WHERE id = ?"
            + fresh_filter(self._ttl),
            (id,),
        )

        if row is None:
            return None

        return validate_model(self.expansion_model, json.loads(row["data"]))

    async def get_all_expansions(self) -> list[ExpansionT]:
        """Return every stored expansion, by id.

        The primary key is the set code, which is chronological in
        practice, so ordering by it costs no column.

        Returns
        -------
        `list[ExpansionT]`
            The expansions, by id. Empty if none are stored.
        """
        rows = await self.fetchall(
            f"SELECT data FROM {self.table_prefix}_expansions WHERE 1"
            + fresh_filter(self._ttl)
            + " ORDER BY id",
        )

        return [
            validate_model(self.expansion_model, json.loads(row["data"]))
            for row in rows
        ]

    async def search_expansions(
        self,
        where: str,
        binds: Sequence[Any],
    ) -> list[ExpansionT]:
        """Return every stored expansion the fragment matches, by id.

        Read whole rather than streamed, unlike `search_cards`: a game
        holds a few hundred sets at most.

        Parameters
        ----------
        where : `str`
            A ``WHERE`` fragment over ``data``, as `SearchQuery.to_sql`
            compiles one. It is interpolated, so nothing a caller wrote
            may reach it unresolved.
        binds : `Sequence[Any]`
            One value per ``?`` in the fragment, in order.

        Returns
        -------
        `list[ExpansionT]`
            The matching expansions. Empty if none match.

        Raises
        ------
        `ModelValidationError`
            If a stored payload fails model validation.
        """
        rows = await self.fetchall(
            f"SELECT data FROM {self.table_prefix}_expansions "
            f"WHERE ({where})"
            + fresh_filter(self._ttl)
            + " ORDER BY id",
            tuple(binds),
        )

        return [
            validate_model(self.expansion_model, json.loads(row["data"]))
            for row in rows
        ]

    async def expansion_is_fresh(self, id: str, max_age: float) -> bool:
        """Return whether an expansion is stored and was fetched within
        `max_age` seconds.

        The expansion half of `card_is_fresh`, and blind to the
        repository's own TTL in the same way.

        Parameters
        ----------
        id : `str`
            The expansion's unique identifier.
        max_age : `float`
            How many seconds old the row may be and still count.

        Returns
        -------
        `bool`
            Whether such a row is held. `False` for an expansion that is
            not stored at all.
        """
        return await self.count(
            f"SELECT COUNT(*) FROM {self.table_prefix}_expansions "
            "WHERE id = ?"
            + fresh_filter(max_age),
            (id,),
        ) > 0
