"""Sketches scrydex.py's API layer rebuilt on Endpoint.

This replaces working code and is not meant to be shipped. The real
`src/scrydex/` is complete and tested; this exists to answer one
question -- what would its transport and resource layers look like if
Endpoint owned them -- against a domain whose shape is already known.

What it shows, and what it leaves out:

| Scrydex concern          | Here                                     |
|--------------------------|------------------------------------------|
| Host, paths, requests    | Endpoint owns it                         |
| Paging envelope          | Declared once as `Page[T]`               |
| Per-game availability    | A game declares only what its API serves |
| Key and team headers     | `ScrydexAuth`, applied to every request  |
| Status to exception      | `ERROR_BASE`, beside the framework's     |
| Credit metering          | `CreditBudget`, on the client's hooks    |
| Storage, coverage, sync  | Absent. Those stay scrydex's own         |

The last row is the finding. Endpoint can own everything above it;
storage is the product, and an API-agnostic framework
cannot reach it.

The parent repository's API endpoint reference records the real API.
"""
from __future__ import annotations
from typing import TYPE_CHECKING, Annotated, Any
from operator import attrgetter

from endpoint import (
    PydanticAdapter,
    AsyncNamespace,
    AsyncResource,
    AsyncClient,
    namespace,
    operation,
    resource,
    Query,
    Path,
)

from .errors import classify_forbidden, read_message, ScrydexError
from .auth import ScrydexAuth
from .models import (
    PriceHistoryPoint,
    SealedProduct,
    Expansion,
    Listing,
    Record,
    Usage,
    Page,
    Card,
)

if TYPE_CHECKING:
    from collections.abc import Mapping
    from typing import Unpack
    from endpoint import ClientOptions


__all__ = (
    "PriceHistory",
    "ScrydexGame",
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


def next_page(
    page: Page[Any], sent: Mapping[str, Any],
) -> dict[str, object] | None:
    """Return the number of the page after this one, or `None`."""
    return None if page.next_page is None else {"page": page.next_page}


# ── Shared Resources ─────────────────────────────────────────────────────────

# One class per endpoint family, mounted only where a game's API serves it.
# The resource vocabulary is shared across games, availability is not, and
# only the mount path differs. The parent repository's API endpoint
# reference records which game serves what.

class PriceHistory(AsyncResource[PriceHistoryPoint]):
    """Dated price observations for one card.

    Costs three credits per page against the real API, and needs the
    Growth plan or above.
    """

    PATH = "/{card_id}/price_history"

    @operation.get("/", next_page=next_page)
    def list(
        self,
        card_id: Annotated[str, Path()],
        page:    Annotated[int, Query()] = 1,
    ) -> Page[PriceHistoryPoint]: ...


class Listings(AsyncResource[Listing]):
    """Marketplace listings for one card."""

    PATH = "/{card_id}/listings"

    @operation.get("/", next_page=next_page)
    def list(
        self,
        card_id: Annotated[str, Path()],
        page:    Annotated[int, Query()] = 1,
    ) -> Page[Listing]: ...


class ExpansionCards(AsyncResource[Card]):
    """The cards belonging to one expansion."""

    PATH = "/{expansion_id}/cards"

    @operation.get("/", next_page=next_page)
    def list(
        self,
        expansion_id: Annotated[str, Path()],
        page:         Annotated[int, Query()] = 1,
        page_size:    Annotated[int, Query()] = MAX_PAGE_SIZE,
    ) -> Page[Card]: ...


class ExpansionSealed(AsyncResource[SealedProduct]):
    """The sealed products belonging to one expansion."""

    PATH = "/{expansion_id}/sealed"

    @operation.get("/", next_page=next_page)
    def list(
        self,
        expansion_id: Annotated[str, Path()],
        page:         Annotated[int, Query()] = 1,
    ) -> Page[SealedProduct]: ...


class Records[RecordT](AsyncNamespace[RecordT]):
    """What every kind of record offers: one of them, by its identifier."""

    @operation.get(
        "/{key}",
        response = Record[RecordT],
        unwrap   = attrgetter("data"),
    )
    def retrieve(self, key: str) -> RecordT: ...


class Catalogue[RecordT](Records[RecordT]):
    """Records a caller searches, and receives whole."""

    @operation.get("/", next_page=next_page)
    def search(
        self,
        q:         Annotated[str | None, Query()] = None,
        page:      Annotated[int, Query()]        = 1,
        page_size: Annotated[int, Query()]        = MAX_PAGE_SIZE,
    ) -> Page[RecordT]: ...


class Cards(Records[Card]):
    """The cards of one game.

    Mounted once per game, at that game's own path. The class does not
    know which game it is serving, which is what makes one declaration
    cover all six.
    """

    PATH = "/cards"

    @resource()
    def price_history(self) -> PriceHistory: ...

    @operation.get("/", next_page=next_page)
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


class PokemonCards(Cards):
    """Pokemon's cards, the only ones served with listings."""

    @resource()
    def listings(self) -> Listings: ...


class Expansions(Catalogue[Expansion]):
    """The expansions of one game."""

    PATH = "/expansions"


class StockedExpansions(Expansions):
    """The expansions of a game that also serves what each one holds."""

    @resource()
    def cards(self) -> ExpansionCards: ...

    @resource()
    def sealed(self) -> ExpansionSealed: ...


class Sealed(Catalogue[SealedProduct]):
    """The sealed products of one game, where its API serves them."""

    PATH = "/sealed"


class Account(AsyncNamespace[Usage]):
    """The account's own metering, outside any game's namespace."""

    PATH = "/account/v1"

    @operation.get("/usage")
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

        async with Scrydex(key, team_id) as sx:
            page = await sx.pokemon_cards.search(q="name:Pikachu")
            card = await sx.pokemon_cards.retrieve("base1-4")
            runs = await sx.pokemon_cards.price_history.list("base1-4")
    """

    HOST    = HOST
    ADAPTER = PydanticAdapter

    ERROR_BASE = ScrydexError
    ERRORS     = {403: classify_forbidden}

    error_message = staticmethod(read_message)

    def __init__(
        self, api_key: str, team_id: str, **options: Unpack[ClientOptions],
    ) -> None:
        super().__init__(auth=ScrydexAuth(api_key, team_id), **options)

    # Pokemon serves the full surface.
    @namespace(path="/pokemon/v1/cards")
    def pokemon_cards(self) -> PokemonCards: ...

    @namespace(path="/pokemon/v1/expansions")
    def pokemon_expansions(self) -> StockedExpansions: ...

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
    def one_piece_expansions(self) -> StockedExpansions: ...

    @namespace()
    def account(self) -> Account: ...


class ScrydexGame(AsyncClient):
    """One game's surface, with the game chosen at construction.

    An alternative to `Scrydex`'s one-attribute-per-game surface, using a
    static binding instead. Both are declared here because the choice
    between them is a real one an SDK faces, and the framework does not
    make it. `Scrydex` gives better completion and a flat surface; this
    gives one mount per resource and a game picked at runtime, so it
    mounts only what every game serves.

    Examples
    --------
    .. code-block:: python

        async with ScrydexGame(key, team_id, game="pokemon") as pokemon:
            page = await pokemon.cards.search(q="name:Pikachu")
    """

    HOST    = HOST
    ADAPTER = PydanticAdapter

    ERROR_BASE = ScrydexError
    ERRORS     = {403: classify_forbidden}

    error_message = staticmethod(read_message)

    def __init__(
        self,
        api_key: str,
        team_id: str,
        game:    str,
        **options: Unpack[ClientOptions],
    ) -> None:
        self.game = game
        super().__init__(
            auth  = ScrydexAuth(api_key, team_id),
            bound = {"game": game},
            **options,
        )

    @namespace(path="/{game}/v1/cards")
    def cards(self) -> Cards: ...

    @namespace(path="/{game}/v1/expansions")
    def expansions(self) -> Expansions: ...
