from __future__ import annotations
from typing import Any, ClassVar, TYPE_CHECKING

from scrydex.models import CardEntity, ExpansionEntity
from scrydex.account import Feature
from scrydex.query import SearchQuery
from scrydex.storage import (
    CardRepository,
    ExpansionRepository,
    table_prefix,
)

from .cards import CardsResource
from .expansions import ExpansionsResource

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from scrydex.clients import Runtime
    from scrydex.lib import TCG
    from scrydex.query import SearchResults


__all__ = (
    "Namespace",
)


class Namespace[CardT: CardEntity, ExpansionT: ExpansionEntity]:
    """One game's records.

    Every read prefers the database, and stores what it has to buy.
    """

    GAME: ClassVar[TCG]

    # A class variable cannot use the class's type parameters.
    CARD_MODEL:      ClassVar[type[Any]]
    EXPANSION_MODEL: ClassVar[type[Any]]

    def __init__(self, runtime: Runtime) -> None:
        storage = runtime.storage
        shared  = (storage, runtime.fetcher)
        rows    = (storage.connection, table_prefix(self.GAME))
        game    = runtime.api.game.bind(game=self.GAME.value)

        self._cards = CardsResource[CardT](
            game,
            CardRepository(*rows, self.CARD_MODEL, runtime.entity_ttl),
            *shared,
        )
        self._expansions = ExpansionsResource[ExpansionT](
            game.expansions,
            ExpansionRepository(
                *rows, self.EXPANSION_MODEL, runtime.entity_ttl,
            ),
            *shared,
        )

    # ── Cards ────────────────────────────────────────────────────────────────

    async def get_card(
        self,
        card_id: str,
        *,
        pop_reports:   bool = False,
        raw_prices:    bool = False,
        graded_prices: bool = False,
    ) -> CardT:
        """Return the card with the given ID.

        Parameters
        ----------
        card_id
            The card's ID, such as ``"me1-1"``.
        pop_reports, raw_prices, graded_prices
            What the card must be up to date in. All three come with every
            card for no extra credit, but a stored card that lacks one, or
            whose data has changed since, is bought again.

        Raises
        ------
        `NotFoundError`
            If neither the database nor the API has the card.
        `PlanAccessError`
            If the card has to be bought and the plan does not include
            something asked for.
        """
        return await self._cards.get(
            card_id,
            features=wanted(pop_reports, raw_prices, graded_prices),
        )

    def get_all_cards(
        self,
        limit: int | None = None,
        *,
        pop_reports:   bool = False,
        raw_prices:    bool = False,
        graded_prices: bool = False,
    ) -> AsyncIterator[CardT]:
        """Iterate over every card of the game.

        This can cost one credit for every 100 cards.

        Parameters
        ----------
        limit
            How many cards to yield. Pages are bought whole, so 101 cards
            cost two pages, and all 200 are stored.
        pop_reports, raw_prices, graded_prices
            What each card must be up to date in, as `get_card` takes them.

        Raises
        ------
        `ValueError`
            If `limit` is below 1.
        `PlanAccessError`
            If a page has to be bought and the plan does not include
            something asked for.

        Examples
        --------
        .. code-block:: python

            async for card in client.pokemon.get_all_cards(limit=100):
                print(card.name)
        """
        return self._cards.get_all(
            limit,
            features=wanted(pop_reports, raw_prices, graded_prices),
        )

    async def get_expansion_cards(
        self,
        expansion_id: str,
        *,
        limit:         int | None = None,
        pop_reports:   bool = False,
        raw_prices:    bool = False,
        graded_prices: bool = False,
    ) -> list[CardT]:
        """Return the cards of one expansion.

        Parameters
        ----------
        limit
            How many cards to return, as `get_all_cards` takes it.
        pop_reports, raw_prices, graded_prices
            What each card must be up to date in, as `get_card` takes them.

        Raises
        ------
        `ValueError`
            If `limit` is below 1.
        `NotFoundError`
            If the API has no such expansion.
        `PlanAccessError`
            If a page has to be bought and the plan does not include
            something asked for.
        """
        return await self._cards.get_in_expansion(
            expansion_id,
            limit,
            features=wanted(pop_reports, raw_prices, graded_prices),
        )

    def search_cards(
        self,
        *,
        local: bool | None = None,
        limit: int | None = None,
        **params: Any,
    ) -> SearchResults[CardT]:
        """Return the cards matching a query.

        Pages are bought as they are pulled, and the cards are stored.

        Parameters
        ----------
        local
            `True` searches the database, for no credit. `False` asks the API.
            `None` takes the database only where the answer is the same: every
            term means one thing in both, and every expansion the query is
            confined to is held whole. An offline client has only the
            database.
        limit
            How many cards to yield. Pages are bought whole.
        **params
            The card's fields to filter by, ANDed. A bare string matches
            loosely, an enum member exactly, and `scrydex.query` has the rest.
            A sub-model's field is nested, ``expansion={"id": ...}``, or
            dotted.

        Raises
        ------
        `ValueError`
            If `limit` is below 1.
        `QueryError`
            If there is no condition, a field or value cannot be searched, or
            `local` is `False` for a filter the API has no form for.

        Examples
        --------
        .. code-block:: python

            async for card in client.pokemon.search_cards(name="Pikachu"):
                print(card.id)
        """
        return self._cards.search(
            SearchQuery(self.CARD_MODEL, params), local=local, limit=limit,
        )

    # ── Expansions ───────────────────────────────────────────────────────────

    async def get_expansion(self, expansion_id: str) -> ExpansionT:
        """Return the expansion with the given ID.

        Every card carries its expansion, so a stored card answers this too.

        Raises
        ------
        `NotFoundError`
            If neither the database nor the API has the expansion.
        """
        return await self._expansions.get(expansion_id)

    def get_all_expansions(self) -> AsyncIterator[ExpansionT]:
        """Iterate over every expansion of the game."""
        return self._expansions.get_all()

    def search_expansions(
        self,
        *,
        local: bool | None = None,
        limit: int | None = None,
        **params: Any,
    ) -> SearchResults[ExpansionT]:
        """Return the expansions matching a query.

        Parameters are those of `search_cards`. Under ``local=None`` the
        database answers if every term means one thing in both places and the
        expansions were read whole within a day. It never reports `complete`.

        Raises
        ------
        `ValueError`
            If `limit` is below 1.
        `QueryError`
            As `search_cards` raises it.
        """
        return self._expansions.search(
            SearchQuery(self.EXPANSION_MODEL, params),
            local=local,
            limit=limit,
        )


def wanted(
    pop_reports: bool, raw_prices: bool, graded_prices: bool,
) -> tuple[Feature, ...]:
    """Return the features a caller asked for by keyword."""
    asked = {
        Feature.POP_REPORTS:   pop_reports,
        Feature.RAW_PRICES:    raw_prices,
        Feature.GRADED_PRICES: graded_prices,
    }
    return tuple(feature for feature, on in asked.items() if on)
