from __future__ import annotations
from typing import TYPE_CHECKING, ClassVar
from abc import ABC, abstractmethod
from contextlib import suppress
from datetime import timedelta
from itertools import batched
import json
import logging
import math
import sqlite3

from pydantic import BaseModel

from scrydex.storage import features_filter
from scrydex.utils import utcnow, validate_model

from .repository import Repository

if TYPE_CHECKING:
    from typing import Any
    from collections.abc import (
        AsyncGenerator,
        Awaitable,
        Callable,
        Collection,
        Iterable,
        Sequence,
    )
    import aiosqlite
    from scrydex.account import Feature
    from scrydex.api import ScrydexResponse


__all__ = (
    "EntityRepository",
    "fresh_filter",
    "oldest_fresh",
)


LOG = logging.getLogger(__name__)

UNWRITABLE = (
    ArithmeticError,
    AttributeError,
    LookupError,
    TypeError,
    ValueError,
    sqlite3.IntegrityError,
    sqlite3.InterfaceError,
    sqlite3.ProgrammingError,
)
"""What writing a record of an unexpected shape can raise."""

ROWS_PER_READ = 100
"""Rows `select` reads at once."""


def oldest_fresh(ttl: float) -> str:
    """Return the stored time of something exactly `ttl` seconds old.

    Every stored time is an aware UTC `isoformat`, so text order is time
    order. A lifetime no date can hold gives empty text, which every time is
    after.
    """
    try:
        return (utcnow() - timedelta(seconds=ttl)).isoformat()
    except OverflowError:
        return ""


def fresh_filter(ttl: float, column: str = "fetched_at") -> str:
    """Return a ``WHERE`` fragment dropping rows older than `ttl` seconds."""
    return f" AND {column} >= '{oldest_fresh(ttl)}'"


class EntityRepository[EntityT: BaseModel](Repository, ABC):
    """One game's rows of one kind.

    A row keeps the payload as JSON and is validated when read.

    Parameters
    ----------
    prefix : `str`
        What the game's tables are named with. It is written into SQL, so
        it must never come from outside the SDK.
    model : `type[EntityT]` | `None`
        What a row is validated into. `None` can write but not read.
    ttl : `float`
        Seconds before a row is passed over by every read.
    """

    KIND: ClassVar[str]
    """The table's name after the prefix."""

    ORDER: ClassVar[str] = "entity.id"

    COLUMNS: ClassVar[str] = "entity.id, entity.data"
    """What a read selects. ``{prefix}`` is replaced."""

    NESTED: ClassVar[tuple[str, ...]] = ()
    """Keys of a record that hold a record of another kind."""

    def __init__(
        self,
        connection: Callable[[], Awaitable[aiosqlite.Connection]],
        prefix:     str,
        model:      type[EntityT] | None = None,
        ttl:        float = math.inf,
    ) -> None:
        super().__init__(connection)
        self.prefix = prefix
        self.table  = f"{prefix}_{self.KIND}"
        self._model = model
        self.ttl    = ttl

    @abstractmethod
    async def upsert(
        self,
        payload: dict[str, Any],
        *,
        served:   Collection[Feature] = (),
        replayed: bool = False,
    ) -> bool:
        """Store a payload stamped with ``fetched_at``.

        Parameters
        ----------
        served : `Collection[Feature]`
            What the plan served with it. A card nobody has graded carries
            no graded price, and only this says that it is up to date.
        replayed : `bool`
            The payload comes from a stored body and not from the API. It
            then never replaces a newer row, nor marks stale data as held.

        Returns
        -------
        `bool`
            Whether the row was written.
        """

    async def store(
        self,
        response: ScrydexResponse,
        *,
        served:   Collection[Feature] = (),
        replayed: bool = False,
    ) -> dict[str, bool]:
        """Store every record of an answer.

        A record that cannot be a row is logged and left out, and does not
        cost the others. The body still holds it.

        Returns
        -------
        `dict[str, bool]`
            Each ID held, and whether this call wrote it. `False` is a newer
            row left alone.
        """
        data    = response.data
        written = {}
        for record in data if isinstance(data, list) else [data]:
            await self.execute("SAVEPOINT record")
            try:
                payload = response.stamp(record, *self.NESTED)
                if not isinstance(payload["id"], str):
                    # SQLite would keep it as text, and no read could match.
                    raise TypeError("the ID is not text")
                written[payload["id"]] = await self.upsert(
                    payload, served=served, replayed=replayed,
                )
            except UNWRITABLE as exc:
                await self.execute("ROLLBACK TO record")
                LOG.warning(
                    "a record of %s cannot be stored (%s)",
                    response.request_key,
                    type(exc).__name__,
                )
            await self.execute("RELEASE record")
        return written

    def decode_record(self, response: ScrydexResponse, record: Any) -> EntityT:
        """Return a record of an answer as its model, without a row.

        Raises
        ------
        `ModelValidationError`
            If the record does not fit the model.
        """
        with suppress(KeyError, TypeError):
            record = response.stamp(record, *self.NESTED)
        return validate_model(self.model, record)

    @property
    def model(self) -> type[EntityT]:
        """The model a row is validated into."""
        if self._model is None:
            raise TypeError(f"{self.table} was opened without a model")
        return self._model

    def decode(self, row: aiosqlite.Row) -> EntityT:
        """Return a row as its model.

        Raises
        ------
        `ModelValidationError`
            If the stored payload does not fit the model.
        """
        return validate_model(self.model, self.payload(row))

    def payload(self, row: aiosqlite.Row) -> dict[str, Any]:
        """Return the payload a row was written from."""
        payload: dict[str, Any] = json.loads(row["data"])
        return payload

    async def get(
        self, id: str, *, features: Collection[Feature] = (),
    ) -> EntityT | None:
        """Return one entity, or `None` if no row satisfies the read."""
        row = await self.fetchone(
            *self._select("entity.id = ?", (id,), features),
        )
        return None if row is None else self.decode(row)

    async def rows(
        self, ids: Iterable[str], *, features: Collection[Feature] = (),
    ) -> dict[str, aiosqlite.Row]:
        """Return the rows of `ids` that satisfy the read, by ID."""
        return await self._rows(ids, features, self.ttl)

    async def _rows(
        self, ids: Iterable[str], features: Collection[Feature], ttl: float,
    ) -> dict[str, aiosqlite.Row]:
        rows = await self.fetchall(
            *self._select(
                "entity.id IN (SELECT value FROM json_each(?))",
                (json.dumps(list(ids)),),
                features,
                ttl,
            ),
        )
        return {row["id"]: row for row in rows}

    async def count_ids(self, ids: Iterable[str]) -> int:
        """Return how many of `ids` are rows, whatever their age."""
        return await self.scalar(
            f"SELECT count(*) FROM {self.table} "
            "WHERE id IN (SELECT value FROM json_each(?))",
            (json.dumps(list(ids)),),
        )

    async def features_held(self, ids: Iterable[str]) -> frozenset[Feature]:
        """Return the features that every one of these rows answers for."""
        return frozenset()

    async def in_expansion(
        self, expansion_id: str, *, features: Collection[Feature] = (),
    ) -> list[EntityT]:
        """Return an expansion's entities, in order."""
        rows = await self.fetchall(
            *self._select("entity.expansion_id = ?", (expansion_id,), features),
        )
        return [self.decode(row) for row in rows]

    async def select(
        self,
        where: str = "1",
        binds: Sequence[Any] = (),
        *,
        limit: int | None = None,
    ) -> AsyncGenerator[EntityT, None]:
        """Yield the entities a ``WHERE`` fragment matches, in order.

        They are chosen before the first is yielded, so a row written
        meanwhile is not given twice, and no statement stays open.

        Parameters
        ----------
        where : `str`
            A fragment over ``entity``. It is written into the statement,
            so values from a caller must be in `binds`.
        """
        chosen = await self.fetchall(
            f"SELECT entity.id FROM {self.table} AS entity WHERE ({where})"
            # SQLite reads a negative limit as none.
            f"{fresh_filter(self.ttl)} ORDER BY {self.ORDER} LIMIT ?",
            (*binds, -1 if limit is None else limit),
        )
        for batch in batched((row["id"] for row in chosen), ROWS_PER_READ):
            # Whatever their age, which was checked when they were chosen.
            rows = await self._rows(batch, (), math.inf)
            for id in batch:
                if id in rows:
                    yield self.decode(rows[id])

    async def count(
        self,
        expansion_id: str | None = None,
        *,
        features: Collection[Feature] = (),
    ) -> int:
        """Return how many rows satisfy a read."""
        scope = "" if expansion_id is None else " AND expansion_id = ?"
        return await self.scalar(
            f"SELECT count(*) FROM {self.table} WHERE 1{scope}"
            f"{features_filter(features)}{fresh_filter(self.ttl)}",
            () if expansion_id is None else (expansion_id,),
        )

    async def is_fresh(self, id: str, max_age: float) -> bool:
        """Return whether a row was fetched within `max_age` seconds.

        The repository's own TTL is not applied.
        """
        return await self.scalar(
            f"SELECT count(*) FROM {self.table} WHERE id = ?"
            f"{fresh_filter(max_age)}",
            (id,),
        ) > 0

    def _select(
        self,
        where:    str,
        binds:    Sequence[Any],
        features: Collection[Feature] = (),
        ttl:      float | None        = None,
    ) -> tuple[str, Sequence[Any]]:
        columns = self.COLUMNS.replace("{prefix}", self.prefix)
        max_age = self.ttl if ttl is None else ttl
        return (
            f"SELECT {columns} FROM {self.table} AS entity WHERE ({where})"
            f"{features_filter(features)}{fresh_filter(max_age)}"
            f" ORDER BY {self.ORDER}",
            binds,
        )

    async def _write(
        self, values: dict[str, Any], updates: dict[str, str], replayed: bool,
    ) -> bool:
        """Insert or replace one row, and return whether it was written.

        Parameters
        ----------
        values
            Each column and its value. The first is the key.
        updates
            Expressions that replace the new value of a column when a row
            is already held.
        """
        names       = list(values)
        assignments = ", ".join(
            f"{name} = {updates.get(name, f"excluded.{name}")}"
            for name in names[1:]
        )
        newer  = " WHERE excluded.fetched_at >= entity.fetched_at"
        cursor = await self.execute(
            f"INSERT INTO {self.table} AS entity ({", ".join(names)}) "
            f"VALUES ({", ".join("?" * len(names))}) "
            f"ON CONFLICT ({names[0]}) DO UPDATE SET {assignments}"
            f"{newer if replayed else ""}",
            tuple(values.values()),
        )
        return cursor.rowcount > 0
