from __future__ import annotations
from typing import TYPE_CHECKING, Any
import json

from scrydex.storage import Repository, oldest_fresh
from scrydex.utils import validate_model

from .enums import ListingSort
from .models import ListingSnapshot

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import datetime


__all__ = (
    "ListingRepository",
)


class ListingRepository(Repository):
    """Listing snapshots. Each is one row, by card and order."""

    async def get(
        self, card_id: str, sort: ListingSort,
    ) -> ListingSnapshot | None:
        """Return a snapshot whatever its age, which it carries itself."""
        row = await self.fetchone(
            "SELECT * FROM scrydex_pokemon_listings "
            "WHERE card_id = ? AND sort = ?",
            (card_id, sort),
        )
        if row is None:
            return None
        return validate_model(ListingSnapshot, {
            **dict(row),
            "params": json.loads(row["params"]),
            "data":   json.loads(row["data"]),
        })

    async def upsert(
        self,
        card_id:    str,
        sort:       ListingSort,
        params:     dict[str, Any],
        listings:   Sequence[dict[str, Any]],
        updated_at: datetime,
    ) -> None:
        """Store a snapshot, replacing the one of that card and order.

        Parameters
        ----------
        params : `dict[str, Any]`
            The query it was bought with, for buying it again.
        """
        await self.execute(
            "INSERT OR REPLACE INTO scrydex_pokemon_listings "
            "(card_id, sort, params, data, updated_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                card_id,
                sort,
                json.dumps(params),
                json.dumps(listings),
                updated_at.isoformat(),
            ),
        )

    async def oldest(
        self, card_id: str | None, min_age: float | None, limit: int,
    ) -> list[tuple[str, ListingSort, int]]:
        """Return the card, order and size of the oldest snapshots.

        The listings are not read, so one the models reject can still be
        replaced.

        Parameters
        ----------
        card_id : `str` | `None`
            Only this card's.
        min_age : `float` | `None`
            Only those older than this many seconds.
        """
        where, binds = ["1"], list[Any]()
        if card_id is not None:
            where.append("card_id = ?")
            binds.append(card_id)
        if min_age is not None:
            where.append("updated_at < ?")
            binds.append(oldest_fresh(min_age))
        rows = await self.fetchall(
            "SELECT card_id, sort, json_extract(params, '$.n') AS n "
            f"FROM scrydex_pokemon_listings WHERE {" AND ".join(where)} "
            "ORDER BY updated_at LIMIT ?",
            (*binds, limit),
        )
        return [
            (row["card_id"], ListingSort(row["sort"]), row["n"])
            for row in rows
        ]
