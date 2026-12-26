from __future__ import annotations
from typing import Any, ClassVar, TYPE_CHECKING

from scrydex.models import CardEntity, ExpansionEntity, ProductEntity
from scrydex.account import Feature
from scrydex.errors import UnsupportedLanguageError, UnsupportedResourceError
from scrydex.lib import SyncResult
from scrydex.query import SearchQuery
from scrydex.storage import (
    CardRepository,
    ExpansionRepository,
    ProductRepository,
    table_prefix,
)

from .cards import CardsResource
from .expansions import ExpansionsResource
from .products import ProductsResource

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from scrydex.clients import Runtime
    from datetime import timedelta
    from scrydex.api import GameAPI
    from scrydex.lib import TCG
    from scrydex.lib.language import Language
    from scrydex.lib.language_code import LanguageCode
    from scrydex.query import SearchResults


__all__ = (
    "Namespace",
)


class Namespace[
    CardT:      CardEntity,
    ExpansionT: ExpansionEntity,
    ProductT:   ProductEntity,
]:
    """One game's records.

    Every ``get_`` prefers the database, and stores what it has to buy. Every
    ``sync_`` buys again, whatever is held.
    """

    GAME: ClassVar[TCG]

    LANGUAGES: ClassVar[tuple[LanguageCode, ...]] = ()
    """The languages with collections of their own on the API."""

    # A class variable cannot use the class's type parameters.
    CARD_MODEL:      ClassVar[type[Any]]
    EXPANSION_MODEL: ClassVar[type[Any]]
    PRODUCT_MODEL:   ClassVar[type[Any] | None] = None
    """`None` for a game without sealed products."""

    def __init__(self, runtime: Runtime) -> None:
        storage = runtime.storage
        shared  = (storage, runtime.fetcher)
        rows    = (storage.connection, table_prefix(self.GAME))
        game    = runtime.api.game.bind(game=self.GAME.value)

        self._runtime = runtime
        self._game    = game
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
        self._products = None if self.PRODUCT_MODEL is None else (
            ProductsResource[ProductT](
                game,
                ProductRepository(
                    *rows, self.PRODUCT_MODEL, runtime.entity_ttl,
                ),
                *shared,
            )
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

        Pages are bought as they are pulled, and the cards are stored. The
        same search again is answered from its stored pages, for no credit
        and as they were then, until ``storage.endpoint_ttl`` has passed.
        That is never by default.

        Parameters
        ----------
        local
            `True` searches the database, for no credit. `False` asks the
            API, or takes its stored answer to the same search.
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

    async def sync_cards(
        self,
        *,
        card_id:       str | None = None,
        expansion_id:  str | None = None,
        max_age:       timedelta | None = None,
        language:      Language | LanguageCode | str | None = None,
        pop_reports:   bool = False,
        raw_prices:    bool = False,
        graded_prices: bool = False,
    ) -> int:
        """Buy cards again, store them, and return how many.

        Naming neither a card nor an expansion buys every card of the game,
        at one credit for every 100.

        Parameters
        ----------
        card_id
            Buy this card only.
        expansion_id
            Buy one expansion's cards only.
        max_age
            Buy nothing that was already bought this recently. `None` always
            buys. Only age counts: data that an event has marked stale since
            is spared too, so leave this out to sync after a price event.
        language
            Buy one language's cards only, where the API separates them. It
            does nothing with `card_id`, which names one printing.
        pop_reports, raw_prices, graded_prices
            What the plan must include. It is checked before a credit is
            spent.

        Returns
        -------
        `int`
            How many cards were stored, so 0 if `max_age` prevented it.

        Raises
        ------
        `ValueError`
            If both IDs are given.
        `StorageRequiredError`
            If storage is disabled.
        `UnsupportedLanguageError`
            If the API does not separate this language.
        `NotFoundError`
            If the API has no such card or expansion.
        `PlanAccessError`
            If the plan does not include something asked for.
        `ModelValidationError`
            If the one card asked for cannot be stored. It was paid for.
        `LocalOnlyError`
            If the client is offline.

        Examples
        --------
        .. code-block:: python

            await client.pokemon.sync_cards(
                expansion_id="base1", max_age=timedelta(hours=12),
            )
        """
        self._runtime.require_storage("sync_cards")
        game     = self._in_language(language)
        features = wanted(pop_reports, raw_prices, graded_prices)
        check_scope("card", card_id, expansion_id)
        if card_id is not None:
            return await self._cards.sync_record(card_id, max_age, features)
        pages = game.cards if expansion_id is None else (
            game.expansions.cards.bind(expansion_id=expansion_id)
        )
        return await self._cards.sync_pages(pages, max_age, features)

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

    async def sync_expansions(
        self,
        *,
        expansion_id: str | None = None,
        max_age:      timedelta | None = None,
        language:     Language | LanguageCode | str | None = None,
    ) -> int:
        """Buy expansions again, store them, and return how many.

        Their cards are left alone.

        Parameters
        ----------
        expansion_id
            Buy this expansion only. `None` buys them all.
        max_age, language
            As `sync_cards` takes them.

        Raises
        ------
        `StorageRequiredError`
            If storage is disabled.
        `UnsupportedLanguageError`
            If the API does not separate this language.
        `NotFoundError`
            If the API has no such expansion.
        `ModelValidationError`
            If the one expansion asked for cannot be stored. It was paid for.
        `LocalOnlyError`
            If the client is offline.
        """
        self._runtime.require_storage("sync_expansions")
        game = self._in_language(language)
        if expansion_id is not None:
            return await self._expansions.sync_record(expansion_id, max_age)
        return await self._expansions.sync_pages(game.expansions, max_age)

    # ── Sealed products ──────────────────────────────────────────────────────

    async def get_product(self, product_id: str) -> ProductT:
        """Return the sealed product with the given ID.

        Raises
        ------
        `NotFoundError`
            If neither the database nor the API has the product.
        `UnsupportedResourceError`
            If the game has no sealed products.
        """
        return await self._sealed.get(product_id)

    def get_all_products(self) -> AsyncIterator[ProductT]:
        """Iterate over every sealed product of the game.

        Raises
        ------
        `UnsupportedResourceError`
            If the game has no sealed products.
        """
        return self._sealed.get_all()

    async def get_expansion_products(
        self, expansion_id: str,
    ) -> list[ProductT]:
        """Return the sealed products of one expansion.

        Raises
        ------
        `NotFoundError`
            If the API has no such expansion.
        `UnsupportedResourceError`
            If the game has no sealed products.
        """
        return await self._sealed.get_in_expansion(expansion_id)

    def search_products(
        self,
        *,
        local: bool | None = None,
        limit: int | None = None,
        **params: Any,
    ) -> SearchResults[ProductT]:
        """Return the sealed products matching a query.

        Parameters are those of `search_cards`, except that ``local=None``
        always asks the API: an expansion's products come out over time, so
        the database may lack one.

        Raises
        ------
        `ValueError`
            If `limit` is below 1.
        `QueryError`
            As `search_cards` raises it.
        `UnsupportedResourceError`
            If the game has no sealed products.
        """
        products = self._sealed
        assert self.PRODUCT_MODEL is not None
        return products.search(
            SearchQuery(self.PRODUCT_MODEL, params), local=local, limit=limit,
        )

    async def sync_products(
        self,
        *,
        product_id:   str | None = None,
        expansion_id: str | None = None,
        max_age:      timedelta | None = None,
    ) -> int:
        """Buy sealed products again, store them, and return how many.

        Parameters
        ----------
        product_id
            Buy this product only.
        expansion_id
            Buy one expansion's products only. Neither buys them all.
        max_age
            As `sync_cards` takes it.

        Raises
        ------
        `UnsupportedResourceError`
            If the game has no sealed products.
        `ValueError`
            If both IDs are given.
        `StorageRequiredError`
            If storage is disabled.
        `NotFoundError`
            If the API has no such product or expansion.
        `ModelValidationError`
            If the one product asked for cannot be stored. It was paid for.
        `LocalOnlyError`
            If the client is offline.
        """
        products = self._sealed
        self._runtime.require_storage("sync_products")
        check_scope("product", product_id, expansion_id)
        if product_id is not None:
            return await products.sync_record(product_id, max_age)
        pages = self._game.sealed if expansion_id is None else (
            self._game.expansions.sealed.bind(expansion_id=expansion_id)
        )
        return await products.sync_pages(pages, max_age)

    # ── Everything ───────────────────────────────────────────────────────────

    async def sync_catalog(
        self,
        *,
        expansion_id: str | None = None,
        max_age:      timedelta | None = None,
        language:     Language | LanguageCode | str | None = None,
    ) -> SyncResult:
        """Buy expansions, cards and sealed products again, in that order.

        An unknown expansion therefore raises before its cards are bought.

        Parameters
        ----------
        expansion_id
            Buy one expansion, and its cards and products, only.
        max_age
            As `sync_cards` takes it, for each of the three.
        language
            As `sync_cards` takes it. The API does not separate products, so
            it buys those of every language.

        Returns
        -------
        `SyncResult`
            How many of each were stored. It unpacks as
            ``cards, expansions, products``.

        Raises
        ------
        `StorageRequiredError`
            If storage is disabled.
        `UnsupportedLanguageError`
            If the API does not separate this language.
        `NotFoundError`
            If the API has no such expansion.
        `LocalOnlyError`
            If the client is offline.
        """
        expansions = await self.sync_expansions(
            expansion_id=expansion_id, max_age=max_age, language=language,
        )
        cards = await self.sync_cards(
            expansion_id=expansion_id, max_age=max_age, language=language,
        )
        products = 0 if self._products is None else await self.sync_products(
            expansion_id=expansion_id, max_age=max_age,
        )
        return SyncResult(cards, expansions, products)

    @property
    def _sealed(self) -> ProductsResource[ProductT]:
        if self._products is None:
            raise UnsupportedResourceError(self.GAME.value, "products")
        return self._products

    def _in_language(
        self, language: Language | LanguageCode | str | None,
    ) -> GameAPI:
        """Return the API's collections of one language, or of all of them.

        Parameters
        ----------
        language
            An enum member of any game counts by its name, and text by its
            code, in either case.
        """
        if language is None:
            return self._game
        name = getattr(language, "name", None)
        for code in self.LANGUAGES:
            if name == code.name or str(language).upper() == code.value:
                return self._runtime.api.localized.bind(
                    game=self.GAME.value, language=code.value.lower(),
                )
        raise UnsupportedLanguageError(
            self.GAME.value,
            language,
            tuple(code.name.title() for code in self.LANGUAGES),
        )


def check_scope(kind: str, id: str | None, expansion_id: str | None) -> None:
    """Raise `ValueError` for a sync of a record and an expansion at once."""
    if id is not None and expansion_id is not None:
        raise ValueError(
            f"sync one {kind} or one expansion's {kind}s, not both: "
            f"{kind}_id={id!r} and expansion_id={expansion_id!r}",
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
