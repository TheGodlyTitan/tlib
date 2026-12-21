"""Sketches scrydex.py's API layer rebuilt on Endpoint.

This replaces working code and is not meant to be shipped. The real
`src/scrydex/` is complete and tested; this exists to answer one
question -- what would its transport and resource layers look like if
Endpoint owned them -- against a domain whose shape is already known.

What it shows, and what it leaves out:

| Scrydex concern          | Here                                    |
|--------------------------|-----------------------------------------|
| Host, paths, requests    | Endpoint owns it                        |
| Paging envelope          | Declared once as `Page[T]`              |
| Per-game availability    | A game declares only what its API serves |
| API-key auth             | `ApiKeyAuth`, declared once             |
| Status to exception      | `ERRORS`, extending the framework's     |
| Storage, coverage, sync  | Absent. Those stay scrydex's own        |
| Credit metering          | Absent. See ``ISSUES.md`` issue 7       |

The last two rows are the finding. Endpoint can own everything above the
line; everything below it is the product, and an API-agnostic framework
cannot reach it.

The parent repository's API endpoint reference records the real API.
"""
from __future__ import annotations
from typing import Annotated

from endpoint import (
    PydanticAdapter,
    AsyncNamespace,
    async_operation,
    AsyncResource,
    AsyncClient,
    ApiKeyAuth,
    NotFoundError,
    RateLimitError,
    namespace,
    OpMethod,
    resource,
    Query,
    Path,
)

from .models import (
    PriceHistoryPoint,
    SealedProduct,
    Expansion,
    Listing,
    Usage,
    Page,
    Card,
)


__all__ = (
    "PriceHistory",
    "CreditCapError",
    "ScrydexError",
    "Expansions",
    "Listings",
    "Scrydex",
    "HOST",
)


HOST = "https://api.scrydex.com"
"""The real Scrydex host. Nothing in this sketch is pointed at it by
default; the tests drive it through a mock transport."""

MAX_PAGE_SIZE = 100
"""The API's documented maximum, which is also its default."""


# ── Errors ───────────────────────────────────────────────────────────────────

class ScrydexError:
    """Mixin reading the detail Scrydex puts on an error body."""

    @property
    def detail(self) -> str | None:
        """Return the API's error message, or `None` if absent."""
        body = getattr(self, "body", None)
        if isinstance(body, dict):
            message = body.get("detail") or body.get("message")
            return message if isinstance(message, str) else None
        return None


class CardNotFoundError(ScrydexError, NotFoundError):
    """No card exists with the requested identifier in that game."""


class CreditCapError(ScrydexError, RateLimitError):
    """The account's credit cap was reached.

    Shares HTTP 429 with ordinary rate limiting, so a caller separates
    them by `detail` rather than by status.
    """


# ── Shared Resources ─────────────────────────────────────────────────────────

# One class per endpoint family, mounted only where a game's API serves it.
# The resource vocabulary is shared across games, availability is not, and
# only the mount path differs. The parent repository's API endpoint
# reference records which game serves what.

class PriceHistory(AsyncResource[PriceHistoryPoint]):
    """Dated price observations for one card or product.

    Costs three credits per page against the real API, and needs the
    Growth plan or above.
    """

    PATH = "/{card_id}/price_history"

    @async_operation(OpMethod.GET, "/")
    def list(
        self,
        card_id: Annotated[str, Path()],
        page:    Annotated[int, Query()] = 1,
    ) -> Page[PriceHistoryPoint]: ...


class Listings(AsyncResource[Listing]):
    """Marketplace listings for one card or product."""

    PATH = "/{card_id}/listings"

    @async_operation(OpMethod.GET, "/")
    def list(
        self,
        card_id: Annotated[str, Path()],
        page:    Annotated[int, Query()] = 1,
    ) -> Page[Listing]: ...


class ExpansionCards(AsyncResource[Card]):
    """The cards belonging to one expansion."""

    PATH = "/{expansion_id}/cards"

    @async_operation(OpMethod.GET, "/")
    def list(
        self,
        expansion_id: Annotated[str, Path()],
        page:         Annotated[int, Query()] = 1,
        page_size:    Annotated[int, Query()] = MAX_PAGE_SIZE,
    ) -> Page[Card]: ...


class ExpansionSealed(AsyncResource[SealedProduct]):
    """The sealed products belonging to one expansion."""

    PATH = "/{expansion_id}/sealed"

    @async_operation(OpMethod.GET, "/")
    def list(
        self,
        expansion_id: Annotated[str, Path()],
        page:         Annotated[int, Query()] = 1,
    ) -> Page[SealedProduct]: ...


class Cards(AsyncNamespace[Card]):
    """The cards of one game.

    Mounted once per game, at that game's own path. The class does not
    know which game it is serving, which is what makes one declaration
    cover all six.
    """

    PATH   = "/cards"
    ERRORS = {404: CardNotFoundError}

    @resource()
    def price_history(self) -> PriceHistory: ...

    @resource()
    def listings(self) -> Listings: ...

    @async_operation(OpMethod.GET, "/")
    def search(
        self,
        q:         Annotated[str | None, Query()] = None,
        page:      Annotated[int, Query()]        = 1,
        page_size: Annotated[int, Query()]        = MAX_PAGE_SIZE,
        select:    Annotated[str | None, Query()] = None,
    ) -> Page[Card]:
        """Search this game's cards.

        Parameters
        ----------
        q
            A Scrydex query string. `None` returns the collection
            unfiltered, which still costs one credit per page.
        page_size
            Records per page, at most `MAX_PAGE_SIZE`. The API ignores an
            out-of-range value rather than rejecting it, so a caller
            that oversteps pays for a page it did not ask for.
        """
        ...

    @async_operation(OpMethod.GET, "/{card_id}")
    def retrieve(self, card_id: str) -> Card: ...


class Expansions(AsyncNamespace[Expansion]):
    """The expansions of one game."""

    PATH = "/expansions"

    @resource()
    def cards(self) -> ExpansionCards: ...

    @resource()
    def sealed(self) -> ExpansionSealed: ...

    @async_operation(OpMethod.GET, "/")
    def search(
        self,
        q:         Annotated[str | None, Query()] = None,
        page:      Annotated[int, Query()]        = 1,
        page_size: Annotated[int, Query()]        = MAX_PAGE_SIZE,
    ) -> Page[Expansion]: ...

    @async_operation(OpMethod.GET, "/{expansion_id}")
    def retrieve(self, expansion_id: str) -> Expansion: ...


class Sealed(AsyncNamespace[SealedProduct]):
    """The sealed products of one game, where its API serves them."""

    PATH = "/sealed"

    @resource()
    def price_history(self) -> PriceHistory: ...

    @async_operation(OpMethod.GET, "/")
    def search(
        self,
        q:    Annotated[str | None, Query()] = None,
        page: Annotated[int, Query()]        = 1,
    ) -> Page[SealedProduct]: ...

    @async_operation(OpMethod.GET, "/{product_id}")
    def retrieve(self, product_id: str) -> SealedProduct: ...


class Account(AsyncNamespace[Usage]):
    """The account's own metering, outside any game's namespace."""

    PATH = "/v1/account"

    @async_operation(OpMethod.GET, "/usage")
    def usage(self) -> Usage:
        """Return this period's credit consumption.

        Costs no credit, which is what lets an SDK enforce a cap before
        spending against it.
        """
        ...


# ── The Client ───────────────────────────────────────────────────────────────

class Scrydex(AsyncClient):
    """The Scrydex API across every game it serves.

    Each game mounts the same resource classes at its own path segment,
    and mounts only what its API actually serves -- Pokemon gets
    `sealed`, MTG does not. The real SDK encodes the same table in
    the parent repository's API endpoint reference.

    Examples
    --------
    .. code-block:: python

        async with Scrydex(api_key=key) as sx:
            page = await sx.pokemon_cards.search(q="name:Pikachu")
            card = await sx.pokemon_cards.retrieve("base1-4")
            runs = await sx.pokemon_cards.price_history.list("base1-4")
    """

    HOST    = HOST
    ADAPTER = PydanticAdapter

    def __init__(self, api_key: str, **options: object) -> None:
        super().__init__(
            auth = ApiKeyAuth(api_key, name="X-Api-Key", location="header"),
            **options,  # type: ignore[arg-type]
        )

    # Pokemon serves the full surface.
    @namespace(path="/pokemon/v1/cards")
    def pokemon_cards(self) -> Cards: ...

    @namespace(path="/pokemon/v1/expansions")
    def pokemon_expansions(self) -> Expansions: ...

    @namespace(path="/pokemon/v1/sealed")
    def pokemon_sealed(self) -> Sealed: ...

    # Lorcana serves cards and expansions, with no sealed products.
    @namespace(path="/lorcana/v1/cards")
    def lorcana_cards(self) -> Cards: ...

    @namespace(path="/lorcana/v1/expansions")
    def lorcana_expansions(self) -> Expansions: ...

    # Magic's path segment is spelled out rather than abbreviated.
    @namespace(path="/magicthegathering/v1/cards")
    def mtg_cards(self) -> Cards: ...

    @namespace(path="/magicthegathering/v1/expansions")
    def mtg_expansions(self) -> Expansions: ...

    @namespace(path="/onepiece/v1/cards")
    def one_piece_cards(self) -> Cards: ...

    @namespace(path="/onepiece/v1/expansions")
    def one_piece_expansions(self) -> Expansions: ...

    @namespace()
    def account(self) -> Account: ...


class ScrydexGame(AsyncClient):
    """One game's surface, with the game chosen at construction.

    An alternative to `Scrydex`'s one-attribute-per-game surface, using a
    static binding instead. Both are declared here because the choice
    between them is a real one an SDK faces, and the framework does not
    make it. `Scrydex` gives better completion and a flat surface; this
    gives one mount per resource and a game picked at runtime.

    Examples
    --------
    .. code-block:: python

        async with ScrydexGame(api_key=key, game="pokemon") as pokemon:
            page = await pokemon.cards.search(q="name:Pikachu")
    """

    HOST    = HOST
    ADAPTER = PydanticAdapter

    def __init__(self, api_key: str, game: str, **options: object) -> None:
        self.game = game
        super().__init__(
            auth  = ApiKeyAuth(api_key, name="X-Api-Key", location="header"),
            bound = {"game": game},
            **options,  # type: ignore[arg-type]
        )

    @namespace(path="/{game}/v1/cards")
    def cards(self) -> Cards: ...

    @namespace(path="/{game}/v1/expansions")
    def expansions(self) -> Expansions: ...

    @namespace(path="/{game}/v1/sealed")
    def sealed(self) -> Sealed: ...
