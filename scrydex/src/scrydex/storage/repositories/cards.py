"""The card tables of a game, and the two dynamic halves of a card.

What differs between games is the model a row validates into and the
prefix its tables are named with, both of which the caller constructing
one passes in. The queries, the promoted columns and the freshness
filters do not.

Nothing here imports a game namespace.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
import json
import math

from scrydex.models import (
    PopulationReport,
    CardEntity,
    CardPrice,
)
from scrydex.utils import validate_model

from .base import (
    fresh_filter,
    Repository,
)
from .expansions import ExpansionRepository
from .includes import (
    includes_filter,
    CardIncludes,
)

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
    "CardRepository",
)


DYNAMIC = """,
            (SELECT json_group_array(json_array(r.variant, json(r.data)))
               FROM {prefix}_pop_reports AS r
              WHERE r.card_id = cards.id) AS pop_reports,
            (SELECT json_group_array(
                        json_array(p.variant, p.kind, json(p.data)))
               FROM {prefix}_prices AS p
              WHERE p.card_id = cards.id) AS prices"""
"""The two dynamic halves of a card, read back alongside its row.

Correlated subqueries rather than a join, so one card is still one row
and the reads below differ only in their ``WHERE``. ``json()`` is what
nests the stored text as JSON rather than embedding it as a string, and
an empty table answers ``'[]'``, which `inline` reads as the card
having no rows there.
"""


def split(
    payload: dict[str, Any],
) -> tuple[
    dict[str, Any],
    list[tuple[str, str]],
    list[tuple[str, str, str]],
]:
    """Return a card payload split into the three writes it becomes.

    The variants keep every other field they arrived with, including
    ones the SDK has never heard of.

    Parameters
    ----------
    payload : `dict[str, Any]`
        The card payload, as the API served it.

    Returns
    -------
    `tuple[dict[str, Any], list[tuple[str, str]], list[tuple[str, str, str]]]`
        The card itself, one pop report per variant, and one price group
        per variant and kind. The card's two dynamic keys are emptied
        rather than removed, because five of the six variant models
        require ``prices`` and a stored payload has to validate on its
        own if `inline` finds nothing to put back. An absent or null
        ``variants`` is left exactly as it was.
    """
    card = dict(payload)
    pop_reports: list[tuple[str, str]] = []
    prices: list[tuple[str, str, str]] = []
    variants: list[dict[str, Any]] = []

    for variant in payload.get("variants") or ():
        variant = dict(variant)
        name    = variant["name"]

        # Absent and empty are different, and neither is a row. The
        # card's `includes_pop_report` bit is what keeps the
        # distinction, so nothing is lost by storing no row for a card
        # nobody has graded.
        if reports := variant.get("pop_reports"):
            pop_reports.append((name, json.dumps(reports)))

        by_kind: dict[str, list[Any]] = {}
        for price in variant.get("prices") or ():
            by_kind.setdefault(price["type"], []).append(price)
        prices += [
            (name, kind, json.dumps(group))
            for kind, group in by_kind.items()
        ]

        variant["pop_reports"] = []
        variant["prices"] = []
        variants.append(variant)

    if isinstance(payload.get("variants"), list):
        card["variants"] = variants

    return card, pop_reports, prices


def inline(row: Any) -> dict[str, Any]:
    """Return a card row with its pop reports and prices put back on its
    variants.

    The inverse of `split`.

    Parameters
    ----------
    row : `Any`
        A card row carrying ``data``, ``pop_reports`` and ``prices``.

    Returns
    -------
    `dict[str, Any]`
        The card payload. A card with no rows in either table is
        returned untouched, which is both what a card the API served no
        prices for looks like and what a row written before the split
        looks like, whose ``data`` still holds both inline.

    Notes
    -----
    Price kinds are sorted so raw precedes graded, the order the API
    serves them in. Position carries no meaning in either model.
    """
    card        = json.loads(row["data"])
    pop_reports = dict(json.loads(row["pop_reports"]))
    prices: dict[str, list[Any]] = {}

    for variant, _kind, group in sorted(
        json.loads(row["prices"]), key=lambda entry: entry[1], reverse=True,
    ):
        prices.setdefault(variant, []).extend(group)

    if not pop_reports and not prices:
        return card

    for variant in card.get("variants") or ():
        name = variant["name"]
        variant["pop_reports"] = pop_reports.get(name, [])
        variant["prices"] = prices.get(name, [])

    return card


class CardRepository[CardT: CardEntity](Repository):
    """A game's cards, read and written through one object.

    One row per card and the whole payload in ``data``, beside the two
    dynamic halves a card carries -- its pop reports and its prices --
    which are a row per variant in their own tables. A scalar column is
    promoted only where a query below filters or orders on one, which is
    ``expansion_id`` and ``expansion_sort_order`` and nothing else.
    Everything else stays in the JSON, where a field the SDK has not
    learned yet is kept rather than dropped.

    `upsert_card` takes the payload and the ``get_*`` methods validate
    on the way out, so what comes back is what the API sent. A payload
    must carry the ``fetched_at`` that `ScrydexResponse.stamp` puts on
    it, and ``stamp(record, "expansion")``, which embeds one.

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
    model : `type[CardT]` | `None`
        The model every row validates into. `None`, the default, is a
        write-only repository, such as the one a rebuild runs on: the
        ``get_*`` methods then raise `AttributeError` rather than
        returning something unvalidated.
    ttl : `float`
        How many seconds a stored row stays valid. Defaults to
        infinity.
    """

    card_model: type[CardT]
    """The game's card model, which every card row validates into."""

    expansions: ExpansionRepository[Any]
    """The expansion write path of the same game, on the same connection.

    A card carries its whole expansion, and on some games that is the
    only way an expansion is ever stored, so `upsert_card` writes it
    alongside the card. Writing one needs no model, so this one has
    none and reads nothing back.
    """

    def __init__(
        self,
        connection: Callable[[], Awaitable[aiosqlite.Connection]],
        prefix:     str,
        model:      type[CardT] | None = None,
        ttl:        float = math.inf,
    ) -> None:
        super().__init__(connection, ttl)
        self.table_prefix = prefix
        if model is not None:
            self.card_model = model
        self.expansions = ExpansionRepository(connection, prefix, ttl=ttl)

    # Cards

    @property
    def _dynamic(self) -> str:
        """Return the SQL projection for this game's dynamic card data."""
        return DYNAMIC.format(prefix=self.table_prefix)

    async def upsert_card(self, payload: dict[str, Any]) -> None:
        """Store a card, its pop reports and its prices, and the
        expansion it carries.

        Transactions belong to the caller.

        Parameters
        ----------
        payload : `dict[str, Any]`
            The card payload, carrying the ``fetched_at`` that
            `ScrydexResponse.stamp` puts on it and on its expansion.
        """
        # What the payload holds is read off the payload, because the
        # models cannot tell an absent `pop_reports` from an empty one.
        includes = CardIncludes.of(payload)
        # The pop reports and the prices come out here and go into their
        # own tables below, so `data` is the card and not the market.
        card, pop_reports, prices = split(payload)
        await self.execute(
            f"""
            INSERT INTO {self.table_prefix}_cards (
                id, expansion_id, expansion_sort_order, data,
                includes_pop_report, includes_raw_prices,
                includes_graded_prices, fetched_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT (id) DO UPDATE SET
                expansion_id = excluded.expansion_id,
                expansion_sort_order = excluded.expansion_sort_order,
                data = excluded.data,
                includes_pop_report = excluded.includes_pop_report,
                includes_raw_prices = excluded.includes_raw_prices,
                includes_graded_prices = excluded.includes_graded_prices,
                fetched_at = excluded.fetched_at
            """,
            (
                payload["id"],
                payload["expansion"]["id"],
                payload["expansion_sort_order"],
                json.dumps(card),
                includes.pop_reports,
                includes.raw_prices,
                includes.graded_prices,
                payload["fetched_at"],
            ),
        )
        await self._upsert_dynamic(
            payload["id"], payload["fetched_at"], pop_reports, prices,
        )
        # A card carries its whole expansion, so the expansion row rides
        # along free, which may be the only way an expansion is ever
        # stored on a game the API serves no expansion collection for.
        # It is not a foreign key: neither write waits on the other.
        await self.expansions.upsert_expansion(payload["expansion"])

    async def _upsert_dynamic(
        self,
        card_id:     str,
        fetched_at:  str,
        pop_reports: Sequence[tuple[str, str]],
        prices:      Sequence[tuple[str, str, str]],
    ) -> None:
        """Replace a card's pop report and price rows with the ones its
        newest payload carried.

        Deleted first rather than upserted over, because the key is the
        variant and the payload decides which variants there are: a card
        that lost one, or whose graded prices stopped being served,
        would otherwise keep the row of the last payload that had them,
        and `inline` would restore a row absent from the newest payload.

        Transactions belong to the caller, which is what makes the
        delete and the inserts one unit with the card row they came
        from.

        Parameters
        ----------
        card_id : `str`
            The card whose rows to replace.
        pop_reports : `list[tuple[str, str]]`
            One variant and its pop report payload per entry.
        prices : `list[tuple[str, str, str]]`
            One variant, kind and price group payload per entry.
        fetched_at : `str`
            When the payload was fetched, in ISO 8601.
        """
        for table in ("pop_reports", "prices"):
            await self.execute(
                f"DELETE FROM {self.table_prefix}_{table} WHERE card_id = ?",
                (card_id,),
            )

        for variant, data in pop_reports:
            await self.execute(
                f"INSERT INTO {self.table_prefix}_pop_reports "
                "(card_id, variant, data, fetched_at) VALUES (?, ?, ?, ?)",
                (card_id, variant, data, fetched_at),
            )

        for variant, kind, data in prices:
            await self.execute(
                f"INSERT INTO {self.table_prefix}_prices "
                "(card_id, variant, kind, data, fetched_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (card_id, variant, kind, data, fetched_at),
            )

    async def get_pop_reports(
        self, card_id: str,
    ) -> dict[str, list[PopulationReport]]:
        """Return one card's population reports by variant, without the
        card.

        Parameters
        ----------
        card_id : `str`
            The card whose reports to read.

        Returns
        -------
        `dict[str, list[PopulationReport]]`
            The reports held for each variant that has any. Empty if the
            card is not stored, or is stored and carries none, which
            ``get_card(pop_reports=True)`` is what tells apart.

        Raises
        ------
        `ModelValidationError`
            If a stored report fails model validation.
        """
        rows = await self.fetchall(
            f"SELECT variant, data FROM {self.table_prefix}_pop_reports "
            "WHERE card_id = ?"
            + fresh_filter(self._ttl)
            + " ORDER BY variant",
            (card_id,),
        )

        return {
            row["variant"]: [
                validate_model(PopulationReport, report)
                for report in json.loads(row["data"])
            ]
            for row in rows
        }

    async def get_prices(
        self, card_id: str, *, kind: str | None = None,
    ) -> dict[str, list[CardPrice]]:
        """Return one card's prices by variant, without the card.

        Parameters
        ----------
        card_id : `str`
            The card whose prices to read.
        kind : `str` | `None`
            ``"raw"`` or ``"graded"`` to read one kind alone, which is
            one indexed lookup rather than a filter over both. `None`,
            the default, reads every kind the card carries.

        Returns
        -------
        `dict[str, list[CardPrice]]`
            The prices held for each variant that has any. Empty if the
            card is not stored, or carries no price of the kind asked
            for.

        Raises
        ------
        `ModelValidationError`
            If a stored price fails model validation.
        """
        rows = await self.fetchall(
            f"SELECT variant, data FROM {self.table_prefix}_prices "
            "WHERE card_id = ?"
            + (" AND kind = ?" if kind is not None else "")
            + fresh_filter(self._ttl)
            + " ORDER BY variant, kind DESC",
            (card_id, kind) if kind is not None else (card_id,),
        )

        prices: dict[str, list[CardPrice]] = {}
        for row in rows:
            prices.setdefault(row["variant"], []).extend(
                validate_model(CardPrice, price)
                for price in json.loads(row["data"])
            )
        return prices

    async def get_card(
        self,
        id: str,
        *,
        pop_reports:   bool = False,
        raw_prices:    bool = False,
        graded_prices: bool = False,
    ) -> CardT | None:
        """Return one card from the database.

        Parameters
        ----------
        id : `str`
            The card's unique identifier.
        pop_reports, raw_prices, graded_prices : `bool`
            Narrow the read to rows that carry them. A row written
            before the SDK asked for one reads as absent, so the caller
            falls through to the API and pays once to fill it in. Each
            defaults to `False`.

        Returns
        -------
        `CardT` | `None`
            The card, or `None` if no row satisfies the read. It may
            still exist upstream: what a miss means is the caller's to
            decide.

        Raises
        ------
        `ModelValidationError`
            If the stored payload fails model validation.
        """
        row = await self.fetchone(
            f"SELECT cards.data{self._dynamic} "
            f"FROM {self.table_prefix}_cards AS cards WHERE cards.id = ?"
            + includes_filter(pop_reports, raw_prices, graded_prices)
            + fresh_filter(self._ttl),
            (id,),
        )

        if row is None:
            return None

        return validate_model(self.card_model, inline(row))

    async def count_cards(
        self,
        *,
        expansion_id:  str | None = None,
        pop_reports:   bool = False,
        raw_prices:    bool = False,
        graded_prices: bool = False,
    ) -> int:
        """Return how many cards are stored.

        Counting only the rows that carry the requested includes is what
        makes a collection held without them read as incomplete, so the
        walk that fills them in still runs.

        Parameters
        ----------
        expansion_id : `str` | `None`
            Count one expansion's cards rather than the catalogue's.
            A promoted, indexed column, so this costs no scan. `None`,
            the default, counts every stored card.
        pop_reports, raw_prices, graded_prices : `bool`
            Count only rows that carry them. Each defaults to `False`.

        Returns
        -------
        `int`
            How many rows match.
        """
        scoped = "" if expansion_id is None else " AND expansion_id = ?"
        return await self.count(
            f"SELECT COUNT(*) FROM {self.table_prefix}_cards WHERE 1"
            + scoped
            + includes_filter(pop_reports, raw_prices, graded_prices)
            + fresh_filter(self._ttl),
            () if expansion_id is None else (expansion_id,),
        )

    async def get_all_cards(self) -> AsyncGenerator[CardT, None]:
        """Yield every stored card, in expansion then set order.

        The rows are read as they are yielded, so a catalogue too large
        to hold in memory is still readable. `count_cards` is what
        answers how many there are without building them.

        Yields
        ------
        `CardT`
            Each stored card. Yields nothing if none are stored.
        """
        rows = self.stream(
            f"SELECT cards.data{self._dynamic} "
            f"FROM {self.table_prefix}_cards AS cards WHERE 1"
            + fresh_filter(self._ttl)
            + " ORDER BY cards.expansion_id, cards.expansion_sort_order",
        )

        async for row in rows:
            yield validate_model(self.card_model, inline(row))

    async def search_cards(
        self, where: str, binds: Sequence[Any],
    ) -> AsyncGenerator[CardT, None]:
        """Yield every stored card the fragment matches, in expansion
        then set order.

        Parameters
        ----------
        where : `str`
            A ``WHERE`` fragment over ``cards.data``, as
            `SearchQuery.to_sql` compiles one. It is interpolated, so
            nothing a caller wrote may reach it unresolved.
        binds : `Sequence[Any]`
            One value per ``?`` in the fragment, in order.

        Yields
        ------
        `CardT`
            Each matching stored card. Yields nothing if none match,
            which is also what an empty table answers.

        Raises
        ------
        `ModelValidationError`
            If a stored payload fails model validation.
        """
        rows = self.stream(
            f"SELECT cards.data{self._dynamic} "
            f"FROM {self.table_prefix}_cards AS cards WHERE ({where})"
            + fresh_filter(self._ttl)
            + " ORDER BY cards.expansion_id, cards.expansion_sort_order",
            tuple(binds),
        )

        async for row in rows:
            yield validate_model(self.card_model, inline(row))

    async def get_expansion_cards(
        self,
        expansion_id: str,
        *,
        pop_reports:   bool = False,
        raw_prices:    bool = False,
        graded_prices: bool = False,
    ) -> list[CardT]:
        """Return every card in an expansion, in set order.

        Parameters
        ----------
        expansion_id : `str`
            The expansion whose cards to read.
        pop_reports, raw_prices, graded_prices : `bool`
            Leave out rows that do not carry them, so the caller's own
            count of what came back decides whether the set is held in
            the shape it asked for. Each defaults to `False`.

        Returns
        -------
        `list[CardT]`
            The matching cards. Empty if none are stored.
        """
        rows = await self.fetchall(
            f"SELECT cards.data{self._dynamic} "
            f"FROM {self.table_prefix}_cards AS cards "
            "WHERE cards.expansion_id = ?"
            + includes_filter(pop_reports, raw_prices, graded_prices)
            + fresh_filter(self._ttl)
            + " ORDER BY cards.expansion_sort_order",
            (expansion_id,),
        )

        return [
            validate_model(self.card_model, inline(row))
            for row in rows
        ]

    async def card_is_fresh(self, id: str, max_age: float) -> bool:
        """Return whether a card is stored and was fetched within
        `max_age` seconds.

        Blind to the repository's own TTL and to what the row carries,
        unlike every read above: a sync is told how old is too old at
        the call site.

        Parameters
        ----------
        id : `str`
            The card's unique identifier.
        max_age : `float`
            How many seconds old the row may be and still count.

        Returns
        -------
        `bool`
            Whether such a row is held. `False` for a card that is not
            stored at all.
        """
        return await self.count(
            f"SELECT COUNT(*) FROM {self.table_prefix}_cards WHERE id = ?"
            + fresh_filter(max_age),
            (id,),
        ) > 0

    async def mark_stale(
        self,
        expansion_ids: Sequence[str],
        *,
        pop_reports:   bool = False,
        raw_prices:    bool = False,
        graded_prices: bool = False,
    ) -> int:
        """Mark one kind of data stale on every card of the named
        expansions.

        Clears the ``includes_*`` bit rather than the row or its
        ``fetched_at``: the bit is already what a read filters on, so a
        card whose raw prices are cleared reads as absent to
        ``get_card(raw_prices=True)`` and unchanged to every other call.
        The rest of the card stays bought. Nothing is deleted and
        nothing is requested.

        Transactions belong to the caller.

        Parameters
        ----------
        expansion_ids : `Sequence[str]`
            The expansions that changed. Empty clears nothing.
        pop_reports, raw_prices, graded_prices : `bool`
            Which bits to clear. Each defaults to `False`, and asking
            for nothing clears nothing.

        Returns
        -------
        `int`
            How many rows were touched. `0` without touching the file
            when nothing was asked for or no expansion was named.
        """
        columns = [
            column
            for column, wanted in (
                ("includes_pop_report", pop_reports),
                ("includes_raw_prices", raw_prices),
                ("includes_graded_prices", graded_prices),
            )
            if wanted
        ]
        if not columns or not expansion_ids:
            return 0

        # Interpolated because SQLite takes no parameter in the place of
        # a column name, and these are three constants above rather than
        # anything a caller names. The IDs themselves are bound.
        assignments  = ", ".join(f"{column} = 0" for column in columns)
        placeholders = ", ".join("?" for _ in expansion_ids)

        cursor = await self.execute(
            f"UPDATE {self.table_prefix}_cards SET {assignments} "
            f"WHERE expansion_id IN ({placeholders})",
            tuple(expansion_ids),
        )
        return cursor.rowcount
