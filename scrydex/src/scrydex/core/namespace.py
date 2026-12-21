"""Holds the namespace base every game package inherits from.

A namespace builds one game's API paths, sends every request through
`Namespace._request`, and holds the resources that answer for each
endpoint family.
"""
from __future__ import annotations
from typing import TYPE_CHECKING, ClassVar
import logging

from scrydex.errors import (
    UnsupportedLanguageError,
    UnsupportedResourceError,
    LocalOnlyError,
    NotFoundError,
)
from scrydex.api import (
    ScrydexResponse,
    request_key,
    path_parts
)
from scrydex.query import SearchQuery
from scrydex.utils import utcnow
from scrydex.lib import SyncResult
from scrydex.models import CardEntity, ExpansionEntity, ProductEntity
from .expansions import ExpansionsResource
from .cards import CardsResource
from .products import ProductsResource

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from datetime import timedelta
    from typing import Any

    from scrydex.query import SearchResults
    from scrydex.lib import TCG, Language, LanguageCode

    from .client import NamespaceHost


__all__ = (
    "Namespace",
)


LOG = logging.getLogger(__name__)


class Namespace[
    CardT:      CardEntity,
    ExpansionT: ExpansionEntity,
    ProductT:   ProductEntity,
]:
    """One game's API surface, bound to the client that owns the runtime.

    Builds this game's paths, sends its requests, and holds the three
    resources that answer for it: cards, expansions, and the sealed
    products of the games whose API serves them. Every EU-facing call
    is here, each forwarding to one resource.

    A subclass declares which game it is and which models its rows
    validate into, and binds `CardT`, `ExpansionT` and `ProductT` to
    those models. A game whose API serves no sealed products leaves
    `PRODUCT_MODEL` unset and binds `ProductT` to `Never`; its product
    calls then raise `UnsupportedResourceError` before anything is
    spent.

    The three searches take their fields as keywords, which this
    signature cannot type; each game restates them under
    `TYPE_CHECKING` to name its own params `TypedDict`.

    Examples
    --------
    ```
    class LorcanaNamespace(Namespace[LorcanaCard, LorcanaExpansion, Never]):
        GAME            = TCG.LORCANA
        CARD_MODEL      = LorcanaCard
        EXPANSION_MODEL = LorcanaExpansion
    ```
    """

    GAME: ClassVar[TCG]
    """Which game this namespace serves, as the API path segment for it."""

    API_VERSION: ClassVar[str]  = "v1"
    """The API version segment every path for this namespace carries."""

    LANGUAGES: ClassVar[tuple[LanguageCode, ...]] = ()
    """The language path segments this namespace's API serves.

    Empty unless a subclass overrides it, and a namespace leaving it empty
    refuses every language asked of it. These are the shared
    `scrydex.lib.LanguageCode` members rather than the namespace's own card
    languages, so one list types every namespace. Which games the API
    serves a language segment for is recorded in
    ``docs/api-endpoints.md``.
    """

    # The three models below are `type[Any]` because a `ClassVar` cannot
    # carry a type parameter: typing them as `type[CardEntity]` would
    # infer `CardsResource[CardEntity]` below and fail the return type of
    # every retrieval. The instance annotations carry `CardT`,
    # `ExpansionT` and `ProductT` instead.

    CARD_MODEL: ClassVar[type[Any]]
    """The model every card of this namespace validates into."""

    EXPANSION_MODEL: ClassVar[type[Any]]
    """The model every expansion of this namespace validates into."""

    PRODUCT_MODEL: ClassVar[type[Any] | None] = None
    """The model every sealed product of this namespace validates into.

    `None`, the default, is a game whose API serves no sealed products:
    it has no products resource, and every product call raises
    `UnsupportedResourceError`.
    """

    _cards: CardsResource[CardT]
    _expansions: ExpansionsResource[ExpansionT]
    _products: ProductsResource[ProductT] | None

    def __init__(self, client: NamespaceHost) -> None:
        self._client = client
        # Each resource builds its own rows off the host: the connection
        # and the entity TTL are the client's, and a namespace holds no
        # storage state of its own.
        #
        # The model is passed in because a type parameter is not there at
        # runtime, so a resource cannot learn its model any other way.
        self._cards      = CardsResource(self, self.CARD_MODEL)
        self._expansions = ExpansionsResource(self, self.EXPANSION_MODEL)
        self._products   = (
            ProductsResource(self, self.PRODUCT_MODEL)
            if self.PRODUCT_MODEL is not None else None
        )

    def _require[ResourceT](
        self, resource: ResourceT | None, name: str,
    ) -> ResourceT:
        """Return one of this namespace's resources, or refuse the call.

        Parameters
        ----------
        resource : `ResourceT` | `None`
            The resource the call needs, `None` where this namespace has
            no model for that family.
        name : `str`
            What the family is called, as the refusal names it.

        Returns
        -------
        `ResourceT`
            The resource.

        Raises
        ------
        `UnsupportedResourceError`
            If this namespace's API serves no such family. Raised before
            the request, so it costs no credit.
        """
        if resource is None:
            game = self.GAME.value
            raise UnsupportedResourceError(game, name)
        return resource

    def _url(self, *parts: str, language: str | None = None) -> str:
        base_path = f"/{self.GAME.value}/{self.API_VERSION}"
        if language is not None:
            base_path = f"{base_path}/{language}"
        return "/".join([base_path, *(p.strip("/") for p in parts)])

    def _language_path(
        self, language: Language | LanguageCode | str | None,
    ) -> str | None:
        """Return the API path segment for a language this namespace serves.

        Parameters
        ----------
        language : `Language` | `LanguageCode` | `str` | `None`
            The language to resolve. An enum member is matched by member
            name, so any namespace's own `Language` resolves; a string is
            matched against the code, ignoring case.

        Returns
        -------
        `str` | `None`
            The lowercase path segment, or `None` when `language` is
            `None`.

        Raises
        ------
        `UnsupportedLanguageError`
            If this namespace's API serves no path segment for it.
        """
        if language is None:
            return None

        name = getattr(language, "name", None)
        for code in self.LANGUAGES:
            if name == code.name or str(language).upper() == code.value:
                return code.value.lower()

        game = self.GAME.value
        raise UnsupportedLanguageError(
            game,
            language,
            tuple(code.name.title() for code in self.LANGUAGES),
        )

    async def _request(
        self,
        path:   str,
        params: dict[str, Any] | None = None,
        *,
        stored_ok: bool = True,
    ) -> ScrydexResponse:
        """Return the response for a path, storing its body before
        anything parses it.

        Every API request the SDK sends passes through here. The body is
        committed to storage in its own transaction, ahead of any model,
        so a payload the models reject is still a payload the caller
        owns.

        Parameters
        ----------
        path : `str`
            The API path to request, already carrying the namespace and
            version segments.
        params : `dict[str, Any]` | `None`
            Query parameters to send. `None` sends none.
        stored_ok : `bool`
            Whether a stored body may answer instead of a new request.
            A stored body older than `StorageConfig.endpoint_ttl` does
            not answer, and a TTL of `None` means a stored body never
            expires. Defaults to `True`.

        Returns
        -------
        `ScrydexResponse`
            The response, replayed from storage or newly fetched.

        Raises
        ------
        `NotFoundError`
            If the client has no API session and `path` names a record by
            ID that storage does not hold.
        `LocalOnlyError`
            If the client has no API session and the request could not be
            answered from storage.
        """
        storage = self._client._storage  # naming: ignore[VIS013] -- host contract
        ttl     = self._client.config.storage.endpoint_ttl

        if stored_ok:
            stored = await storage.responses.get(
                request_key(path, params),
            )
            if stored is not None and (
                ttl is None or utcnow() - stored.fetched_at <= ttl
            ):
                LOG.debug("replayed stored response for %s", path)
                return ScrydexResponse.from_stored(stored)

        # A client with no session is a local one, and this is where its
        # reads end. What the caller was after decides which refusal it
        # gets: a record named by ID is simply not found, while a
        # collection or a read refusing stored bytes wanted the API.
        if self._client._http is None:  # naming: ignore[VIS013] -- host contract
            tcg, resource, id = path_parts(path)
            if id and stored_ok:
                raise NotFoundError(tcg, resource, id)
            raise LocalOnlyError(path)

        # Nothing reaches the API before the plan is read and the
        # credentials are proved. Free after the first call.
        await self._client._read_plan()  # naming: ignore[VIS013] -- host contract

        response = await self._client._http.get(  # naming: ignore[VIS013]
            path, params,
        )
        async with storage.transaction():
            await storage.responses.upsert(
                response.to_stored(self.API_VERSION),
            )
        return response

    # Cards

    async def get_card(
        self,
        card_id: str,
        *,
        pop_reports:   bool = False,
        raw_prices:    bool = False,
        graded_prices: bool = False,
    ) -> CardT:
        """Return the card with the given ID.

        Prefers what storage holds; `sync_cards` is how a caller buys
        the card again, and `StorageConfig.entity_ttl` is how a caller
        says once that a stored row stops answering after a while.

        Parameters
        ----------
        card_id : `str`
            The card's unique identifier, such as `"me1-1"`.
        pop_reports, raw_prices, graded_prices : `bool`
            What the returned card must carry. All are fetched together
            at no extra credit, so these say what the caller needs
            rather than what is asked of the API: a card held locally
            without one is bought again. Each defaults to `False`.

        Returns
        -------
        `CardT`
            The card, parsed into this namespace's own model.

        Raises
        ------
        `NotFoundError`
            If neither storage nor the API has a card with that ID.
        `PlanAccessError`
            If `pop_reports`, `raw_prices` or `graded_prices` is asked
            for and the account's plan does not serve it.
        """
        return await self._cards.get(
            card_id,
            pop_reports=pop_reports,
            raw_prices=raw_prices,
            graded_prices=graded_prices,
        )

    # The card catalogue is yielded a card at a time rather than returned
    # whole: a game's runs to tens or hundreds of thousands of cards.
    # Hence `def`, not `async def` -- the async iterator is the return
    # value. One expansion is a few hundred cards, so that one is
    # returned whole.

    def get_all_cards(
        self,
        limit: int | None = None,
        *,
        pop_reports:   bool = False,
        raw_prices:    bool = False,
        graded_prices: bool = False,
    ) -> AsyncIterator[CardT]:
        """Return an asynchronous iterator over every card in the namespace.

        The most expensive call in the SDK: pages are bought whole, and
        `limit` is what bounds the spend. What a page costs is recorded
        in ``docs/usage.md``, and what a catalogue costs in
        ``docs/api-endpoints.md``.

        Parameters
        ----------
        limit : `int` | `None`
            How many cards to yield. Pages are bought whole, so a limit
            of 101 buys 200 cards, yields 101 and stores all 200.
            `None`, the default, yields the whole catalogue.
        pop_reports, raw_prices, graded_prices : `bool`
            What each card must carry. A catalogue held without one is
            not held, so the walk that fills it in runs. Each defaults
            to `False`.

        Returns
        -------
        `AsyncIterator[CardT]`
            Each card: in expansion then set order from storage, or in
            the order the API paged it.

        Raises
        ------
        `ValueError`
            If `limit` is below 1.
        `PlanAccessError`
            If the account's plan does not serve something asked for.
        `CreditCapError`
            If the API refuses a request because the account's credit
            cap is reached. Nothing is counted ahead of the send, so the
            first refusal stops the walk.

        Examples
        --------
        ```
        async for card in client.pokemon.get_all_cards(limit=100):
            print(card.name)

        cards = [c async for c in client.pokemon.get_all_cards(limit=100)]
        ```
        """
        return self._cards.get_all(
            limit         = limit,
            pop_reports   = pop_reports,
            raw_prices    = raw_prices,
            graded_prices = graded_prices,
        )

    # The three searches below take their fields as keywords, and the
    # signature here cannot type them: `**params: Unpack[CardParamsT]`
    # is illegal, mypy taking no `Unpack` of a type variable. Each
    # game therefore restates all three under `TYPE_CHECKING`,
    # annotation-only, to name the params `TypedDict` its keywords mean.
    # A field those stubs would have caught is a `QueryError` with
    # suggestions here anyway, raised before a request is sent.

    def search_cards(
        self,
        *,
        local: bool | None = None,
        limit: int | None = None,
        **params: Any,
    ) -> SearchResults[CardT]:
        """Return the cards matching the query.

        Pages are bought as they are pulled, so a reader that stops
        short stops the spending. The cards are written to storage on the
        way past, so a later ``local=True`` search over the same rows is
        free. No coverage row is written for a search, so `get_all_cards`
        still reports the catalogue unheld afterwards.

        Not a coroutine: the results object is the return value, and the
        walk is awaited through it.

        Parameters
        ----------
        local : `bool` | `None`
            Which source answers. `True` is the database, for no credits
            and only over what is already stored. `False` is the API,
            with the API's ordering. `None` -- the default -- lets the
            SDK pick, and it picks the database only where the two are
            provably the same answer: every term means one thing in both
            renderings, and a coverage row vouches for every expansion
            the query is confined to. A `LocalScrydex` takes the
            database whatever is passed.
        limit : `int` | `None`
            How many cards to yield. Pages are bought whole, so a limit
            of 101 buys two pages and yields 101. `None` buys every page
            of the match.
        **params
            The fields to filter by, one keyword each, ANDed. The
            keywords are the card's own fields, declared per namespace as a
            `TypedDict` in its `params` module. A sub-model's field is
            reached by nesting a mapping,
            ``expansion={"id": exact("base1")}``, or dotted, which is no
            identifier and so arrives unpacked --
            ``**{"expansion.id": exact("base1")}``. The two are the same
            query. A bare value matches loosely and an enum member
            exactly; everything else is a `scrydex.query` helper.

        Returns
        -------
        `SearchResults[CardT]`
            The matches, read once, carrying `source`, `as_of`,
            `complete` and `total_count`. Under ``local=None``, `source`
            is `None` until the walk starts, because the choice reads the
            database and this call is not a coroutine.

        Raises
        ------
        `ValueError`
            If `limit` is below 1.
        `QueryError`
            If no field was named at all, if a field does not resolve
            against the card model, if a value belongs to another
            namespace's enum, or if ``local=False`` was asked for with a
            query only the database can answer.
        `CreditCapError`
            If the API refuses a request because the account's credit
            cap is reached.

        Notes
        -----
        Local text matching is SQLite's, whose `LIKE` folds case for
        ASCII only, so a hand-picked ``local=True`` can differ from the
        API's answer. ``docs/queries.md`` records where the two differ.
        """
        model = self._cards.model
        return self._cards.search(
            SearchQuery(model, params),
            local=local,
            limit=limit,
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
        """Return every card in the expansion.

        Prefers the stored set where storage holds all of it;
        `sync_cards(expansion_id=...)` is how a caller walks it again. A
        partly held set is walked in full, because paging is offset-based
        over the whole set.

        Parameters
        ----------
        expansion_id : `str`
            The expansion whose cards to return.
        limit : `int` | `None`
            How many cards to return. Pages are bought whole, and a
            limited walk never completes the set, so storage cannot
            answer for it later. `None`, the default, returns the whole
            expansion.
        pop_reports, raw_prices, graded_prices : `bool`
            What each card must carry. Each defaults to `False`.

        Returns
        -------
        `list[CardT]`
            The expansion's cards, a few hundred at most.

        Raises
        ------
        `ValueError`
            If `limit` is below 1.
        `PlanAccessError`
            If the account's plan does not serve something asked for.
        `NotFoundError`
            If the API serves no such expansion.
        """
        return await self._cards.get_by_expansion(
            expansion_id,
            limit=limit,
            pop_reports=pop_reports,
            raw_prices=raw_prices,
            graded_prices=graded_prices,
        )

    # Expansions

    async def get_expansion(self, expansion_id: str) -> ExpansionT:
        """Return the expansion with the given ID.

        Usually free: every card carries its whole expansion, so a card
        already stored has filled this row in.
        `sync_expansions(expansion_id=...)` buys it again.

        Parameters
        ----------
        expansion_id : `str`
            The expansion's unique identifier, such as `"base1"`.

        Returns
        -------
        `ExpansionT`
            The expansion, parsed into this namespace's own model.

        Raises
        ------
        `NotFoundError`
            If neither storage nor the API has an expansion with that
            ID.
        """
        return await self._expansions.get(expansion_id)

    def get_all_expansions(self) -> AsyncIterator[ExpansionT]:
        """Return an asynchronous iterator over every expansion in the
        namespace.

        Cheap next to the catalogue: a few hundred sets at most. A table
        filled by card sweeps alone does not answer here, because rows
        arriving that way carry no coverage row. `sync_expansions` walks
        the pages again whatever is stored.

        Returns
        -------
        `AsyncIterator[ExpansionT]`
            Each expansion: by ID from storage, or in the order the API
            paged it.
        """
        return self._expansions.get_all()

    def search_expansions(
        self,
        *,
        local: bool | None = None,
        limit: int | None = None,
        **params: Any,
    ) -> SearchResults[ExpansionT]:
        """Return the expansions matching the query.

        The card search's engine against this namespace's expansion
        collection, and the same call shape: one keyword per field of the
        expansion model. No coverage row is written either way.

        Not a coroutine: the results object is the return value, and the
        walk is awaited through it.

        Parameters
        ----------
        local : `bool` | `None`
            Which source answers. `True` is the database, `False` the
            API, `None` -- the default -- the SDK's choice, which here is
            bounded by the age of the stored collection rather than by a
            count. A `LocalScrydex` takes the database whatever is
            passed.
        limit : `int` | `None`
            How many to yield. Pages are bought whole. `None` buys every
            page of the match.
        **params
            The fields to filter by, one keyword each, ANDed. The
            expansion model's own fields, checked against this namespace's
            params `TypedDict`. An expansion carries no sub-model, so
            neither the nested nor the dotted spelling a card takes means
            anything here.

        Returns
        -------
        `SearchResults[ExpansionT]`
            The matches, read once, carrying `source`, `as_of`,
            `complete` and `total_count`. A local answer reports
            ``complete=False`` however much of the match it returned.

        Raises
        ------
        `ValueError`
            If `limit` is below 1.
        `QueryError`
            For any of the reasons `search_cards` raises it.

        Examples
        --------
        ```
        async for expansion in client.pokemon.search_expansions(
            series="Scarlet & Violet"
        ):
            ...
        ```
        """
        model = self._expansions.model
        return self._expansions.search(
            SearchQuery(model, params),
            local=local,
            limit=limit,
        )

    # Syncs

    # A sync is one call per resource, scoped by an optional ID, and it
    # returns a count rather than the records: the expensive thing in
    # this SDK is a collection walk, so a caller who wants one has to
    # name the resource and write the call out.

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
        """Buy cards from the API, write them to storage, and return the
        count.

        One call for all three scopes: `card_id` buys one card,
        `expansion_id` walks one expansion, and neither walks the whole
        catalogue. Nothing already stored answers -- every `get_` prefers
        the row it has, and this is what replaces it.

        The catalogue scope is the most expensive call in the SDK, and
        `max_age` is what stops a scheduled sync paying for it twice in
        a day. What a page costs is recorded in ``docs/usage.md``, and
        what a catalogue costs in ``docs/api-endpoints.md``.

        Nothing is held in memory: each card is counted as it is written
        and dropped.

        Parameters
        ----------
        card_id : `str` | `None`
            Buy one card, such as `"base1-4"`. It need not be stored
            already. `None` leaves the scope to `expansion_id`.
        expansion_id : `str` | `None`
            Buy every card of one expansion, such as `"base1"`. The
            expansion need not be stored already. Mutually exclusive
            with `card_id`. `None` with no `card_id` walks the whole
            catalogue.
        max_age : `timedelta` | `None`
            Spend nothing if what is being synced was bought more
            recently than this. Something storage does not hold is
            always bought. `None`, the default, always buys.
        language : `Language` | `LanguageCode` | `str` | `None`
            Buy only one language's cards, from the language path the
            API serves for this namespace. `None`, the default, buys the
            unsegmented path, which holds every language the namespace has.
            Ignored with `card_id`, an ID already naming one printing.
        pop_reports, raw_prices, graded_prices : `bool`
            What the written rows must carry. All are fetched together
            at no extra credit, so these are an assertion rather than a
            request, and are checked against the plan before a credit is
            spent. Each defaults to `False`.

        Returns
        -------
        `int`
            How many cards were written. `0` for a sync `max_age`
            skipped, which is also what it cost.

        Raises
        ------
        `ValueError`
            If both `card_id` and `expansion_id` are given.
        `StorageRequiredError`
            If the client was configured with `storage.enabled=False`.
        `NotFoundError`
            If the API has no card or expansion with that ID.
        `CreditCapError`
            If the API refuses a request because the account's credit
            cap is reached.
        `LocalOnlyError`
            If the client is a `LocalScrydex`, which has no API to buy
            from.
        `UnsupportedLanguageError`
            If this namespace's API serves no path for `language`.

        Examples
        --------
        ```
        await client.pokemon.sync_cards(card_id="base1-4")
        await client.lorcana.sync_cards(
            expansion_id="FBL", max_age=timedelta(hours=12)
        )
        ```
        """
        return await self._cards.sync(
            entity_id     = card_id,
            expansion_id  = expansion_id,
            max_age       = max_age,
            language      = language,
            pop_reports   = pop_reports,
            raw_prices    = raw_prices,
            graded_prices = graded_prices,
        )

    async def sync_expansions(
        self,
        *,
        expansion_id: str | None = None,
        max_age:      timedelta | None = None,
        language:     Language | LanguageCode | str | None = None,
    ) -> int:
        """Buy expansions from the API, write them to storage, and return
        the count.

        `expansion_id` buys one; no argument walks the whole collection,
        which is a few hundred sets at most. The cards of an expansion
        are not touched, which is `sync_cards(expansion_id=...)`.

        Parameters
        ----------
        expansion_id : `str` | `None`
            Buy one expansion, such as `"base1"`. It need not be stored
            already. `None`, the default, walks the whole collection.
        max_age : `timedelta` | `None`
            Spend nothing if what is being synced was bought more
            recently than this. `None`, the default, always buys.
        language : `Language` | `LanguageCode` | `str` | `None`
            Buy only one language's expansions, from the language path
            the API serves for this namespace. `None`, the default, buys the
            unsegmented path. Ignored with `expansion_id`.

        Returns
        -------
        `int`
            How many expansions were written. `0` for a sync `max_age`
            skipped.

        Raises
        ------
        `StorageRequiredError`
            If the client was configured with `storage.enabled=False`.
        `NotFoundError`
            If the API has no expansion with that ID.
        `LocalOnlyError`
            If the client is a `LocalScrydex`, which has no API to buy
            from.
        `UnsupportedLanguageError`
            If this namespace's API serves no path for `language`.
        """
        return await self._expansions.sync(
            entity_id = expansion_id,
            max_age   = max_age,
            language  = language,
        )

    async def sync_catalog(
        self,
        *,
        expansion_id: str | None = None,
        max_age:      timedelta | None = None,
        language:     Language | LanguageCode | str | None = None,
    ) -> SyncResult:
        """Buy the namespace's whole catalogue and return how many of each
        resource were written.

        Expansions are bought first, then cards. Buying the expansions
        writes the coverage row that lets storage answer
        `get_all_expansions` for free, which a card sweep does not write
        even though it fills the same table. An `expansion_id` the API
        does not serve raises on the expansion, before the cards are
        walked.

        The sealed products are bought last, and counted as `0` for a
        game whose API serves none. `language` does not reach them: the
        API serves a language segment for cards and expansions only, as
        recorded in ``docs/api-endpoints.md``, so a language-scoped
        catalogue buys the whole product collection and its count comes
        back whole.

        A `language` buys the language path the API serves rather than
        the unsegmented one, under a coverage scope of its own, so
        English and Japanese are two catalogues and not one.

        Parameters
        ----------
        expansion_id : `str` | `None`
            Scope the whole call to one expansion. `None`, the default,
            buys the catalogue.
        max_age : `timedelta` | `None`
            Spend nothing on a resource bought more recently than this.
            `None`, the default, always buys.
        language : `Language` | `LanguageCode` | `str` | `None`
            Buy one language's catalogue, from the language path the API
            serves for this namespace. `None`, the default, buys the
            unsegmented path, which holds every language the namespace has.

        Returns
        -------
        `SyncResult`
            The three counts, readable as `result.cards` or unpackable as
            `cards, expansions, products`. A count is `0` where `max_age`
            skipped that resource or the namespace has none.

        Raises
        ------
        `StorageRequiredError`
            If the client was configured with `storage.enabled=False`.
        `NotFoundError`
            If the API has no expansion with that ID.
        `CreditCapError`
            If the API refuses a request because the account's credit
            cap is reached.
        `LocalOnlyError`
            If the client is a `LocalScrydex`, which has no API to buy
            from.
        `UnsupportedLanguageError`
            If this namespace's API serves no path for `language`. Raised by
            the expansions, which are bought first, so nothing has been
            spent.

        Examples
        --------
        ```
        result = await client.pokemon.sync_catalog(
            max_age=timedelta(days=1)
        )
        print(result.cards, result.expansions, result.products)

        # `Language` is the namespace's own -- `scrydex.pokemon.Language`.
        result = await client.pokemon.sync_catalog(
            language=Language.JAPANESE
        )
        ```
        """
        expansions = await self.sync_expansions(
            expansion_id = expansion_id,
            max_age      = max_age,
            language     = language,
        )
        cards = await self.sync_cards(
            expansion_id = expansion_id,
            max_age      = max_age,
            language     = language,
        )
        products = 0 if self._products is None else await self.sync_products(
            expansion_id = expansion_id,
            max_age      = max_age,
        )
        return SyncResult(
            cards=cards, expansions=expansions, products=products,
        )

    # Products

    async def get_product(self, product_id: str) -> ProductT:
        """Return the sealed product with the given ID.

        Prefers what storage holds; `sync_products` is how a caller buys
        it again.

        Parameters
        ----------
        product_id : `str`
            The product's unique identifier.

        Returns
        -------
        `ProductT`
            The product, parsed into this namespace's own model.

        Raises
        ------
        `NotFoundError`
            If neither storage nor the API has a product with that ID.
        `UnsupportedResourceError`
            If this namespace's API serves no sealed products.
        """
        return await self._require(self._products, "products").get(
            product_id,
        )

    # A few thousand products, so the walk is yielded rather than
    # returned, and `def` rather than `async def`: the async iterator is
    # the return value.

    def get_all_products(self) -> AsyncIterator[ProductT]:
        """Return an asynchronous iterator over every sealed product in
        the namespace.

        Served from storage once a walk has held the whole catalogue;
        `sync_products` walks the pages again whatever is stored. There
        is no `limit`, for the reason `get_all_expansions` has none.

        Returns
        -------
        `AsyncIterator[ProductT]`
            Each product: by expansion then ID from storage, or in the
            order the API paged it.

        Raises
        ------
        `UnsupportedResourceError`
            If this namespace's API serves no sealed products.

        Examples
        --------
        ```
        async for product in client.one_piece.get_all_products():
            print(product.name)
        ```
        """
        return self._require(self._products, "products").get_all()

    async def get_expansion_products(
        self, expansion_id: str,
    ) -> list[ProductT]:
        """Return every sealed product in one expansion.

        Prefers the stored set where storage holds all of it.

        Parameters
        ----------
        expansion_id : `str`
            The expansion whose products to return.

        Returns
        -------
        `list[ProductT]`
            The expansion's products, a few dozen at most.

        Raises
        ------
        `UnsupportedResourceError`
            If this namespace's API serves no sealed products.
        """
        return await self._require(
            self._products, "products",
        ).get_by_expansion(expansion_id)

    def search_products(
        self,
        *,
        local: bool | None = None,
        limit: int | None = None,
        **params: Any,
    ) -> SearchResults[ProductT]:
        """Return the sealed products matching the query.

        The card search's engine against this namespace's products, and the
        same call shape: one keyword per field of the product model. No
        coverage row is written either way.

        Not a coroutine: the results object is the return value.

        Parameters
        ----------
        local : `bool` | `None`
            Which source answers. `True` is the database; `False` and
            `None` -- the default -- are both the API, because products
            of an expansion are released over time and storage can never
            claim to hold every product there is. `local=True` searches
            what has been seen.
        limit : `int` | `None`
            How many to yield. Pages are bought whole. `None` buys every
            page of the match.
        **params
            The fields to filter by, one keyword each, ANDed. The product
            model's own fields, checked against this namespace's params
            `TypedDict`.

        Returns
        -------
        `SearchResults[ProductT]`
            The matches, read once, carrying `source`, `as_of`,
            `complete` and `total_count`.

        Raises
        ------
        `ValueError`
            If `limit` is below 1.
        `QueryError`
            For any of the reasons `search_cards` raises it.
        `UnsupportedResourceError`
            If this namespace's API serves no sealed products.

        Examples
        --------
        ```
        async for product in client.one_piece.search_products(
            type=ProductType.BOOSTER_BOX
        ):
            ...
        ```
        """
        products = self._require(self._products, "products")
        return products.search(
            SearchQuery(products.model, params),
            local=local,
            limit=limit,
        )

    async def sync_products(
        self,
        *,
        product_id:   str | None = None,
        expansion_id: str | None = None,
        max_age:      timedelta | None = None,
    ) -> int:
        """Buy sealed products from the API, write them to storage, and
        return the count.

        The products half of `sync_cards`, with the same three scopes:
        `product_id` buys one, `expansion_id` walks one expansion, and
        neither walks the whole catalogue. Nothing already stored
        answers; `get_product` and `get_all_products` prefer storage.

        Parameters
        ----------
        product_id : `str` | `None`
            Buy one product, which need not be stored already. `None`
            leaves the scope to `expansion_id`.
        expansion_id : `str` | `None`
            Buy every product of one expansion. Mutually exclusive with
            `product_id`. `None` with no `product_id` walks the whole
            catalogue.
        max_age : `timedelta` | `None`
            Spend nothing if what is being synced was bought more
            recently than this. `None`, the default, always buys.

        Returns
        -------
        `int`
            How many products were written. `0` for a sync `max_age`
            skipped.

        Raises
        ------
        `ValueError`
            If both `product_id` and `expansion_id` are given.
        `StorageRequiredError`
            If the client was configured with `storage.enabled=False`.
        `NotFoundError`
            If the API serves no such product or expansion.
        `LocalOnlyError`
            If the client is a `LocalScrydex`, which has no API to buy
            from.
        `UnsupportedResourceError`
            If this namespace's API serves no sealed products.
        """
        return await self._require(self._products, "products").sync(
            entity_id    = product_id,
            expansion_id = expansion_id,
            max_age      = max_age,
        )

