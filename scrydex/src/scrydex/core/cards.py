"""Holds the card resource shared by the six games that serve cards.

What differs between games is the model a card validates into and the
repository its rows are read from. The retrieval contract, the page walk
and the coverage bookkeeping are `BaseResource`'s, and are recorded in
``docs/resources.md``.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
import logging

from scrydex.account import Feature
from scrydex.models import CardEntity
from scrydex.storage import CardRepository
from .resource import ExpansionScopedResource

if TYPE_CHECKING:
    from typing import Any
    from collections.abc import AsyncGenerator, Collection, Sequence
    from scrydex.query import SearchQuery
    from .namespace import Namespace


__all__ = (
    "CardsResource",
)


LOG = logging.getLogger(__name__)


class CardsResource[CardT: CardEntity](ExpansionScopedResource[CardT]):
    """``GET /{tcg}/v1/cards[/{id}]`` for one namespace.

    Generic over the namespace's card model, which the namespace passes
    to the constructor. Rows are read and written through the
    `CardRepository` this builds on the host beneath its namespace,
    which is also what writes the expansion a card carries.

    Notes
    -----
    The namespace's ``expansions/{id}/cards`` is served too, by
    `get_by_expansion` and `fetch_by_expansion`.
    """

    PATH    = "cards"
    ENTITY  = "card"
    NESTED  = ("expansion",)
    INCLUDE = "prices,pop_reports"
    """Every ``include`` the card endpoints serve, comma-separated.

    Requesting them costs no extra credit, so every request below asks
    for all of them and one stored body answers every caller. The
    `pop_reports`, `raw_prices` and `graded_prices` keywords are
    therefore read-side assertions about what a card must carry, not
    request parameters.
    """

    COLUMN         = "cards.data"
    ROUTES_LOCAL   = True
    LOCAL_COMPLETE = True

    _repository: CardRepository[CardT]

    def __init__(
        self,
        namespace: Namespace[Any, Any, Any],
        model:     type[CardT] | None = None,
    ) -> None:
        super().__init__(namespace, model)
        connection       = self._storage.connection
        self._repository = CardRepository(
            connection, self._prefix, self.model, self._ttl,
        )

    # Repository bindings

    async def _stored(self, entity_id: str, **features: bool) -> CardT | None:
        card: CardT | None = await self._repository.get_card(
            entity_id, **features,
        )
        return card

    async def _write(self, record: dict[str, Any]) -> None:
        await self._repository.upsert_card(record)

    async def _stored_all(self) -> tuple[int, AsyncGenerator[CardT, None]]:
        # Counted without regard to what a row carries: the coverage row
        # is what says whether the sweep was served prices, because a
        # card nobody has graded carries none on any plan and no count
        # of rows could tell the two apart.
        held: int = await self._repository.count_cards()
        return held, self._repository.get_all_cards()

    def _stored_matches(
        self, where: str, binds: Sequence[Any],
    ) -> AsyncGenerator[CardT, None]:
        rows: AsyncGenerator[CardT, None] = self._repository.search_cards(
            where, binds,
        )
        return rows

    async def _stored_is_fresh(self, entity_id: str, max_age: float) -> bool:
        fresh: bool = await self._repository.card_is_fresh(entity_id, max_age)
        return fresh

    # Hooks

    def _wanted(self, **features: bool) -> tuple[Feature, ...]:
        """Return the features the caller asked a card to come back with.

        Parameters
        ----------
        **features : `bool`
            `pop_reports`, `raw_prices` and `graded_prices`, each
            absent for a caller that did not ask for it.

        Returns
        -------
        `tuple[Feature, ...]`
            What was asked for, in the order the plan reports them.
        """
        return tuple(
            feature
            for feature, asked in (
                (Feature.POP_REPORTS, "pop_reports"),
                (Feature.RAW_PRICES, "raw_prices"),
                (Feature.GRADED_PRICES, "graded_prices"),
            )
            if features.get(asked, False)
        )

    def _served(self, wanted: tuple[Feature, ...]) -> Collection[Feature]:
        """Return the features a finished sweep may claim its records carry.

        Every request asks for every ``include``, so what came back is
        what the account's plan reaches rather than what this caller
        asked for. Reads the plan only if it has already been read, and
        touches the network either way.

        Parameters
        ----------
        wanted : `tuple[Feature, ...]`
            The features the caller asked for, reported when the plan
            has not been read.

        Returns
        -------
        `Collection[Feature]`
            The plan's features, or `wanted` when no plan has been read.
            An understatement here costs one later sweep, because
            `CoverageRepository.upsert` accumulates features rather than
            overwriting them.
        """
        plan = self._client.plan
        return plan.features if plan is not None else wanted

    async def _prefer_local(self, query: SearchQuery[CardT]) -> bool:
        """Return whether storage can answer this query for free and alike.

        Both of these have to hold:

        1. Every term is mode-stable, so its SQL and its ``q`` rendering
           ask the same question. A loose text comparison is not,
           because SQLite's LIKE folds case for ASCII only.
        2. Every expansion the query is confined to is held whole, by
           `CoverageRepository.is_complete` and so against a live count
           of the rows.

        Parameters
        ----------
        query : `SearchQuery[CardT]`
            The query to judge.

        Returns
        -------
        `bool`
            `False` for a query nothing confines to a set of expansions,
            which includes every unscoped query.

        Notes
        -----
        Costs two queries per expansion in scope, and stops at the first
        expansion that is not held whole.
        """
        if not query.mode_stable():
            return False

        scope = query.scope()
        if not scope:
            return False

        for expansion_id in sorted(scope):
            held = await self._repository.count_cards(
                expansion_id=expansion_id,
            )
            if not await self._storage.coverage.is_complete(
                self.expansion_url(expansion_id), held,
            ):
                return False

        return True

    async def mark_stale(
        self,
        expansion_ids: Sequence[str],
        **includes: bool,
    ) -> int:
        """Mark one kind of data stale on every card of the named
        expansions, and return how many rows were touched.

        The resource half of `CardRepository.mark_stale`, which is where
        what clearing a bit means is documented. Nothing is deleted,
        nothing is requested, and the rest of each card stays bought.

        Transactions belong to the caller: `BaseClient._mark_stale`
        holds one over this and the coverage flags together, because the
        two are the halves of one answer.

        Parameters
        ----------
        expansion_ids : `Sequence[str]`
            The expansions that changed. Empty clears nothing.
        **includes : `bool`
            `pop_reports`, `raw_prices` and `graded_prices`, each
            absent for a kind the caller is not clearing. Asking for
            nothing clears nothing.

        Returns
        -------
        `int`
            How many card rows were touched.
        """
        return await self._repository.mark_stale(expansion_ids, **includes)

    async def get_by_expansion(
        self,
        expansion_id: str,
        *,
        limit:         int | None = None,
        pop_reports:   bool = False,
        raw_prices:    bool = False,
        graded_prices: bool = False,
    ) -> list[CardT]:
        """Return every card in the expansion, preferring storage.

        Answers from storage when a coverage row vouches for the whole
        set against a live count of the rows, and hands off to
        `fetch_by_expansion` otherwise. A partly held set is walked in
        full: paging is offset-based over the whole set, so the cards
        already stored sit inside pages that are requested anyway.
        """
        if limit is not None and limit < 1:
            raise ValueError(f"limit must be at least 1, got {limit}")

        scope = self.expansion_url(expansion_id)
        # Read without regard to what a row carries, for the reason
        # `get_all` gives: the coverage row answers for the features.
        held = await self._repository.get_expansion_cards(expansion_id)

        if await self._storage.coverage.is_complete(
            scope,
            len(held),
            features=self._wanted(
                pop_reports   = pop_reports,
                raw_prices    = raw_prices,
                graded_prices = graded_prices,
            ),
        ):
            LOG.debug(
                "served %d cards of expansion %s from storage",
                len(held), expansion_id,
            )
            return held[:limit]

        return await self.fetch_by_expansion(
            expansion_id,
            limit=limit,
            pop_reports=pop_reports,
            raw_prices=raw_prices,
            graded_prices=graded_prices,
            stored_ok=True,
        )

    async def fetch_by_expansion(
        self,
        expansion_id: str,
        *,
        limit:         int | None = None,
        pop_reports:   bool = False,
        raw_prices:    bool = False,
        graded_prices: bool = False,
        stored_ok:     bool = False,
    ) -> list[CardT]:
        """Walk the pages of one expansion's cards and return them.

        `stored_ok` lets stored response bodies answer the pages. A walk
        cut short by `limit` writes no coverage row, so storage cannot
        answer for the set later.
        """
        if limit is not None and limit < 1:
            raise ValueError(f"limit must be at least 1, got {limit}")

        # One expansion is a few hundred cards, so its sweep is
        # collected rather than yielded.
        return [
            card async for card in self._sweep(
                self.expansion_url(expansion_id),
                limit         = limit,
                pop_reports   = pop_reports,
                raw_prices    = raw_prices,
                graded_prices = graded_prices,
                stored_ok     = stored_ok,
            )
        ]
