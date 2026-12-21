from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import timedelta
import json

from .models import ListingSnapshot
from .enums import ListingSort
from scrydex.utils import utcnow, validate_model
from scrydex.storage import Repository

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import datetime
    from typing import Any
    import aiosqlite


__all__ = (
    "PokemonRepository",
)


def snapshot(row: aiosqlite.Row) -> ListingSnapshot:
    """Return one snapshot row, with its two JSON columns parsed."""
    return validate_model(ListingSnapshot, {
        "card_id":    row["card_id"],
        "sort":       row["sort"],
        "params":     json.loads(row["params"]),
        "data":       json.loads(row["data"]),
        "updated_at": row["updated_at"],
    })


class PokemonRepository(Repository):
    """Pokemon's listing snapshots, read and written through one object.

    The one table no other game has, and the one entity table that is
    not a row per entity: a snapshot is the top N listings of one card
    under one sort order, bought in one go and replaced whole. Why that
    is the only honest shape for a listing is in
    `scrydex.pokemon.listings`.

    The table is named outright rather than composed from a prefix,
    because there is only ever the one.

    Transactions belong to the caller.
    """

    async def upsert_snapshot(
        self,
        card_id:    str,
        sort:       ListingSort,
        params:     dict[str, Any],
        listings:   Sequence[dict[str, Any]],
        updated_at: datetime,
    ) -> None:
        """Write one listing snapshot, replacing whatever stood under
        that card and sort order.

        One statement, so the row a reader sees is either the old
        snapshot whole or the new one whole. Nothing merges: a
        snapshot's ``data`` was bought in one go.

        Transactions belong to the caller.

        Parameters
        ----------
        card_id : `str`
            The card the snapshot belongs to.
        sort : `ListingSort`
            The sort order the snapshot is keyed by.
        params : `dict[str, Any]`
            The query the snapshot was bought with, so a refresh can
            replay it.
        listings : `Sequence[dict[str, Any]]`
            The listings themselves, in the rank order the API returned
            them.
        updated_at : `datetime`
            When the whole snapshot was bought.
        """
        await self.execute(
            """
            INSERT INTO scrydex_pokemon_listings (
                card_id, sort, params, data, updated_at
            ) VALUES (?, ?, ?, ?, ?)
            ON CONFLICT (card_id, sort) DO UPDATE SET
                params = excluded.params,
                data = excluded.data,
                updated_at = excluded.updated_at
            """,
            (
                card_id,
                sort.value,
                json.dumps(params),
                json.dumps(list(listings)),
                updated_at.isoformat(),
            ),
        )

    async def get_snapshot(
        self, card_id: str, sort: ListingSort,
    ) -> ListingSnapshot | None:
        """Return one stored snapshot.

        No TTL filter, unlike every other read here: a snapshot carries
        its own age in ``updated_at`` and a caller reads that to decide.
        A hidden snapshot would be indistinguishable from one that was
        never taken, and the two want opposite calls.

        Parameters
        ----------
        card_id : `str`
            The card whose snapshot to read.
        sort : `ListingSort`
            Which sort order's snapshot to read.

        Returns
        -------
        `ListingSnapshot` | `None`
            The snapshot, or `None` if it was never discovered.
        """
        row = await self.fetchone(
            "SELECT card_id, sort, params, data, updated_at "
            "FROM scrydex_pokemon_listings WHERE card_id = ? AND sort = ?",
            (card_id, sort.value),
        )

        if row is None:
            return None

        return snapshot(row)

    async def stale_snapshots(
        self,
        *,
        card_id: str | None = None,
        max_age: float | None = None,
        limit:   int,
    ) -> list[ListingSnapshot]:
        """Return the snapshots a refresh should buy again, stalest
        first.

        Parameters
        ----------
        card_id : `str` | `None`
            Narrow to one card's snapshots. `None` considers every
            stored snapshot.
        max_age : `float` | `None`
            Only snapshots older than this many seconds. `None` takes
            them whatever their age.
        limit : `int`
            How many rows to return. The cap bounds what a refresh can
            pay for before the first request is sent.

        Returns
        -------
        `list[ListingSnapshot]`
            The stalest snapshots first, at most `limit` of them.
        """
        conditions = []
        params: list[Any] = []

        if card_id is not None:
            conditions.append("card_id = ?")
            params.append(card_id)
        if max_age is not None:
            # The inverse of `fresh_filter`, and bound rather than
            # interpolated because this one has a parameter list to put
            # it in. `updated_at` is written as an aware UTC isoformat,
            # so the comparison is lexicographic.
            conditions.append("updated_at < ?")
            params.append(
                (utcnow() - timedelta(seconds=max_age)).isoformat(),
            )

        where = f" WHERE {" AND ".join(conditions)}" if conditions else ""

        rows = await self.fetchall(
            "SELECT card_id, sort, params, data, updated_at "
            f"FROM scrydex_pokemon_listings{where} "
            "ORDER BY updated_at ASC LIMIT ?",
            (*params, limit),
        )

        return [snapshot(row) for row in rows]
