from __future__ import annotations
from typing import Any, ClassVar, TYPE_CHECKING
import json

from scrydex.account import Feature
from scrydex.models import CardEntity, CardPrice, PopulationReport
from scrydex.storage import FEATURE_COLUMNS
from scrydex.utils import validate_model

from .card_payload import join_card, served_features, split_card
from .entity_repository import EntityRepository
from .expansion_repository import ExpansionRepository

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Sequence
    import aiosqlite


__all__ = (
    "CardRepository",
)


class CardRepository[CardT: CardEntity](EntityRepository[CardT]):
    """A game's cards, with their prices and population reports."""

    KIND:   ClassVar[str]             = "cards"
    NESTED: ClassVar[tuple[str, ...]] = ("expansion",)
    ORDER:  ClassVar[str]             = (
        "entity.expansion_id, entity.expansion_sort_order"
    )

    # Subqueries and not a join, so one card is still one row.
    COLUMNS: ClassVar[str] = """entity.id, entity.data,
        (SELECT json_group_array(json_array(variant, json(data)))
           FROM {prefix}_pop_reports
          WHERE card_id = entity.id) AS pop_reports,
        (SELECT json_group_array(json_array(variant, kind, json(data)))
           FROM {prefix}_prices
          WHERE card_id = entity.id) AS prices"""

    def payload(self, row: aiosqlite.Row) -> dict[str, Any]:
        """Return the card's payload, prices and reports included."""
        # `Row` reads by name but is no `Mapping`.
        return join_card(dict(row))

    async def upsert(
        self,
        payload: dict[str, Any],
        *,
        served:   Collection[Feature] = (),
        replayed: bool = False,
    ) -> bool:
        """Store a card, its prices and reports, and its expansion."""
        card, reports, prices = split_card(payload)
        current = served_features(payload).union(served)
        flags   = {
            column: feature in current
            for feature, column in FEATURE_COLUMNS.items()
        }
        # The same body again says nothing new: the row knows what the plan
        # served, and what has gone stale since.
        updates = {
            column: (
                f"CASE WHEN excluded.fetched_at = entity.fetched_at "
                f"THEN entity.{column} "
                f"ELSE excluded.{column} END"
            )
            for column in flags
        } if replayed else {}

        expansions = ExpansionRepository[Any](self._connection, self.prefix)
        await expansions.upsert(payload["expansion"], replayed=replayed)
        written = await self._write(
            {
                "id":                   payload["id"],
                "expansion_id":         payload["expansion"]["id"],
                "expansion_sort_order": payload["expansion_sort_order"],
                "data":                 json.dumps(card),
                **flags,
                "fetched_at":           payload["fetched_at"],
            },
            updates,
            replayed,
        )
        if written:
            await self._replace_details(
                payload["id"], payload["fetched_at"], reports, prices,
            )
        return written

    async def _replace_details(
        self,
        card_id:    str,
        fetched_at: str,
        reports:    dict[str, list[Any]],
        prices:     dict[tuple[str, str], list[Any]],
    ) -> None:
        # Deleted first, so a variant the card lost does not keep its rows.
        for kind in ("pop_reports", "prices"):
            await self.execute(
                f"DELETE FROM {self.prefix}_{kind} WHERE card_id = ?",
                (card_id,),
            )
        for variant, data in reports.items():
            await self.execute(
                f"INSERT INTO {self.prefix}_pop_reports "
                "(card_id, variant, data, fetched_at) VALUES (?, ?, ?, ?)",
                (card_id, variant, json.dumps(data), fetched_at),
            )
        for (variant, kind), data in prices.items():
            await self.execute(
                f"INSERT INTO {self.prefix}_prices "
                "(card_id, variant, kind, data, fetched_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (card_id, variant, kind, json.dumps(data), fetched_at),
            )

    async def features_held(self, ids: Iterable[str]) -> frozenset[Feature]:
        """Return the features that every one of these rows answers for."""
        columns = ", ".join(
            f"coalesce(min({column}), 1) AS {column}"
            for column in FEATURE_COLUMNS.values()
        )
        row = await self.fetchone(
            f"SELECT {columns} FROM {self.table} "
            "WHERE id IN (SELECT value FROM json_each(?))",
            (json.dumps(list(ids)),),
        )
        assert row is not None
        return frozenset(
            feature
            for feature, column in FEATURE_COLUMNS.items()
            if row[column]
        )

    async def get_pop_reports(
        self, card_id: str,
    ) -> dict[str, list[PopulationReport[Any]]]:
        """Return a card's reports by variant.

        Empty for a card with none, one not stored, and one whose reports are
        out of date.
        """
        reports: dict[str, list[PopulationReport[Any]]] = {}
        for variant in await self._variants(card_id, Feature.POP_REPORTS):
            for report in variant.get("pop_reports") or ():
                reports.setdefault(variant["name"], []).append(
                    validate_model(PopulationReport, report),
                )
        return reports

    async def get_prices(
        self, card_id: str, *, kind: str | None = None,
    ) -> dict[str, list[CardPrice[Any]]]:
        """Return a card's prices by variant, without those out of date.

        Parameters
        ----------
        kind : `str` | `None`
            ``"raw"`` or ``"graded"``. `None` returns both.
        """
        features = {
            "raw":    Feature.RAW_PRICES,
            "graded": Feature.GRADED_PRICES,
        }
        prices: dict[str, list[CardPrice[Any]]] = {}
        for each in features if kind is None else (kind,):
            for variant in await self._variants(card_id, features[each]):
                for price in variant.get("prices") or ():
                    if price["type"] == each:
                        prices.setdefault(variant["name"], []).append(
                            validate_model(CardPrice, price),
                        )
        return prices

    async def _variants(
        self, card_id: str, feature: Feature,
    ) -> list[dict[str, Any]]:
        """Return a card's variants, if it is up to date in a feature."""
        row = (await self.rows([card_id], features=[feature])).get(card_id)
        return [] if row is None else self.payload(row).get("variants") or []

    async def mark_stale(
        self,
        expansion_ids: Sequence[str],
        features:      Collection[Feature],
        ids:           Collection[str] | None = None,
    ) -> int:
        """Stop these expansions' cards answering for `features`.

        The cards still answer every read that does not ask for them.

        Parameters
        ----------
        ids : `Collection[str]` | `None`
            Only these cards.

        Returns
        -------
        `int`
            How many cards were marked.
        """
        columns = [
            column
            for feature, column in FEATURE_COLUMNS.items()
            if feature in features
        ]
        if not columns or not expansion_ids:
            return 0
        chosen = None if ids is None else json.dumps(list(ids))
        cursor = await self.execute(
            f"UPDATE {self.table} "
            f"SET {", ".join(f"{column} = 0" for column in columns)} "
            f"WHERE expansion_id IN ({", ".join("?" * len(expansion_ids))}) "
            "AND (? IS NULL OR id IN (SELECT value FROM json_each(?)))",
            (*expansion_ids, chosen, chosen),
        )
        return cursor.rowcount
