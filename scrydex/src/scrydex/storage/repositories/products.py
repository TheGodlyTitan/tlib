"""The sealed product table of a game that serves products.

The same shape as the card table: one row per product, the whole
payload in ``data``, and ``expansion_id`` promoted because
`ProductRepository.get_expansion_products` filters on it. What differs
between games is the model a row validates into and the prefix its table
is named with, both of which the caller constructing one passes in.

Nothing here imports a game namespace.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
import json
import math

from scrydex.models import ProductEntity
from scrydex.utils import validate_model

from .base import (
    fresh_filter,
    Repository,
)
from .expansions import ExpansionRepository

if TYPE_CHECKING:
    from typing import Any
    from collections.abc import (
        AsyncGenerator,
        Awaitable,
        Callable,
        Sequence,
    )

    import aiosqlite


__all__ = (
    "ProductRepository",
)


class ProductRepository[ProductT: ProductEntity](Repository):
    """A game's sealed products, read and written through one object.

    One row per product, the whole payload in ``data``, and
    ``expansion_id`` promoted because `get_expansion_products` filters
    on it. Everything else stays in the JSON, where a field the SDK has
    not learned yet is kept rather than dropped.

    `upsert_product` takes the payload and the ``get_*`` methods
    validate on the way out, so what comes back is what the API sent. A
    payload must carry the ``fetched_at`` that `ScrydexResponse.stamp`
    puts on it, and ``stamp(record, "expansion")``, which embeds one.

    Transactions belong to the caller.

    Parameters
    ----------
    connection : `Callable[[], Awaitable[aiosqlite.Connection]]`
        The opener every query runs against.
    prefix : `str`
        What this game's tables are named with, such as
        ``scrydex_pokemon``. Composed from `TCG.package` and never a
        caller's string: it reaches SQL by f-string, SQLite taking no
        parameter in place of a table name.
    model : `type[ProductT]` | `None`
        The model every row validates into. `None`, the default, is a
        write-only repository, such as the one a rebuild runs on: the
        ``get_*`` methods then raise `AttributeError` rather than
        returning something unvalidated.
    ttl : `float`
        How many seconds a stored row stays valid. Defaults to
        infinity.
    """

    product_model: type[ProductT]
    """The game's product model, which every product row validates
    into."""

    expansions: ExpansionRepository[Any]
    """The expansion write path of the same game, on the same connection.

    A product carries its whole expansion, and on some games that is the
    only way an expansion is ever stored, so `upsert_product` writes it
    alongside the product. Writing one needs no model, so this one has
    none and reads nothing back.
    """

    def __init__(
        self,
        connection: Callable[[], Awaitable[aiosqlite.Connection]],
        prefix:     str,
        model:      type[ProductT] | None = None,
        ttl:        float = math.inf,
    ) -> None:
        super().__init__(connection, ttl)
        self.table_prefix = prefix
        if model is not None:
            self.product_model = model
        self.expansions = ExpansionRepository(connection, prefix, ttl=ttl)

    async def upsert_product(self, payload: dict[str, Any]) -> None:
        """Store a sealed product, replacing any row under the same id.

        Transactions belong to the caller.

        Parameters
        ----------
        payload : `dict[str, Any]`
            The product payload, carrying the ``fetched_at`` that
            `ScrydexResponse.stamp` puts on it and on its expansion.
        """
        # The same shape as a card: `expansion_id` is promoted because
        # `get_expansion_products` filters on it. The product model has
        # no `fetched_at` field and ignores the one stamped onto its
        # payload.
        await self.execute(
            f"""
            INSERT INTO {self.table_prefix}_products (
                id, expansion_id, data, fetched_at
            ) VALUES (?, ?, ?, ?)
            ON CONFLICT (id) DO UPDATE SET
                expansion_id = excluded.expansion_id,
                data = excluded.data,
                fetched_at = excluded.fetched_at
            """,
            (
                payload["id"],
                payload["expansion"]["id"],
                json.dumps(payload),
                payload["fetched_at"],
            ),
        )
        await self.expansions.upsert_expansion(payload["expansion"])

    async def get_product(self, id: str) -> ProductT | None:
        """Return one sealed product from the database.

        Parameters
        ----------
        id : `str`
            The product's unique identifier.

        Returns
        -------
        `ProductT` | `None`
            The product, or `None` if it is not stored. It may still
            exist upstream: what a miss means is the caller's to decide.

        Raises
        ------
        `ModelValidationError`
            If the stored payload fails model validation.
        """
        row = await self.fetchone(
            f"SELECT data FROM {self.table_prefix}_products WHERE id = ?"
            + fresh_filter(self._ttl),
            (id,),
        )

        if row is None:
            return None

        return validate_model(self.product_model, json.loads(row["data"]))

    async def product_is_fresh(self, id: str, max_age: float) -> bool:
        """Return whether a product is stored and was fetched within
        `max_age` seconds.

        The product half of `CardRepository.card_is_fresh`, and blind
        to the repository's own TTL in the same way.

        Parameters
        ----------
        id : `str`
            The product's unique identifier.
        max_age : `float`
            How many seconds old the row may be and still count.

        Returns
        -------
        `bool`
            Whether such a row is held. `False` for a product that is
            not stored at all.
        """
        return await self.count(
            f"SELECT COUNT(*) FROM {self.table_prefix}_products "
            "WHERE id = ?"
            + fresh_filter(max_age),
            (id,),
        ) > 0

    async def count_products(self) -> int:
        """Return how many products are stored."""
        return await self.count(
            f"SELECT COUNT(*) FROM {self.table_prefix}_products WHERE 1"
            + fresh_filter(self._ttl),
        )

    async def get_all_products(self) -> AsyncGenerator[ProductT, None]:
        """Yield every stored product, by expansion then ID.

        The rows are read as they are yielded, the way
        `CardRepository.get_all_cards` does, and `count_products`
        answers how many there are without building them.

        Yields
        ------
        `ProductT`
            Each stored product. Yields nothing if none are stored.
        """
        rows = self.stream(
            f"SELECT data FROM {self.table_prefix}_products WHERE 1"
            + fresh_filter(self._ttl)
            + " ORDER BY expansion_id, id",
        )

        async for row in rows:
            yield validate_model(self.product_model, json.loads(row["data"]))

    async def search_products(
        self,
        where: str,
        binds: Sequence[Any],
    ) -> AsyncGenerator[ProductT, None]:
        """Yield every stored product the fragment matches, by expansion
        then ID.

        Parameters
        ----------
        where : `str`
            A ``WHERE`` fragment over ``data``, as `SearchQuery.to_sql`
            compiles one. It is interpolated, so nothing a caller wrote
            may reach it unresolved.
        binds : `Sequence[Any]`
            One value per ``?`` in the fragment, in order.

        Yields
        ------
        `ProductT`
            Each matching stored product. Yields nothing if none match.

        Raises
        ------
        `ModelValidationError`
            If a stored payload fails model validation.
        """
        rows = self.stream(
            f"SELECT data FROM {self.table_prefix}_products "
            f"WHERE ({where})"
            + fresh_filter(self._ttl)
            + " ORDER BY expansion_id, id",
            tuple(binds),
        )

        async for row in rows:
            yield validate_model(self.product_model, json.loads(row["data"]))

    async def get_expansion_products(
        self,
        expansion_id: str,
    ) -> list[ProductT]:
        """Return every product in an expansion, ordered by ID."""
        rows = await self.fetchall(
            f"SELECT data FROM {self.table_prefix}_products "
            "WHERE expansion_id = ?"
            + fresh_filter(self._ttl)
            + " ORDER BY id",
            (expansion_id,),
        )

        return [
            validate_model(self.product_model, json.loads(row["data"]))
            for row in rows
        ]
