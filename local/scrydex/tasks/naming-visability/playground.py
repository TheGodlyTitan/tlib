"""Run the visibility examples in reviewed.md with python playground.py.

This file stands in for the package root. Two in-memory modules represent
game namespaces. The data and client are fictional and work offline.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import (
    dataclass,
    asdict,
    field,
)
from inspect import signature
from types import ModuleType
from enum import Enum

if TYPE_CHECKING:
    from collections.abc import Iterator


# RULE 1. Follow the export lists to find supported imports
#
# Each rule uses an example file path to show where the code would live.
# LU means a leading underscore. EU means an end user of the SDK.
#
# Start at the root and check each name along the import path. This tells
# EUs which imports they can keep using when maintainers move code around.
# An explicit import can succeed even when the path is unsupported.
#
#     from scrydex import Card             # Root lists Card.
#     from scrydex.pokemon import Rarity   # Both steps are listed.
#     from scrydex.models import Card      # Root omits models.
#
# scrydex/__init__.py
__all__ = (
    "ScrydexClient",
    "ScrydexException",
    "NotFoundError",
    "DEFAULT_TIMEOUT",
    "Card",
    "Price",
    "pokemon",
    "lorcana",
)


# scrydex/pokemon/__init__.py and scrydex/lorcana/__init__.py
# In a package, each game would import Rarity from its own enums module.
# ModuleType lets us show both export lists in one file. Keeping Rarity
# under its game lets the two types share a name without colliding.
pokemon = ModuleType("scrydex.pokemon")
pokemon.__all__ = ("Rarity",)
pokemon.Rarity = Enum("Rarity", ["COMMON", "RARE"], module=pokemon.__name__)

lorcana = ModuleType("scrydex.lorcana")
lorcana.__all__ = ("Rarity",)
lorcana.Rarity = Enum("Rarity", ["COMMON", "RARE"], module=lorcana.__name__)


# scrydex/errors.py
# Export both levels so EUs can catch a missing card specifically or
# handle every SDK failure with one except clause.
class ScrydexException(Exception):
    """Base exception for the sketch client."""


class NotFoundError(ScrydexException):
    """The requested card is absent from the sample data."""


# scrydex/models.py
# get_card() returns Card. EUs also encounter Price through card.price,
# so both types get supported imports. The fields belong to their classes.
@dataclass(frozen=True)
class Price:
    """Market price in US dollars."""

    market: float


@dataclass(frozen=True)
class Card:
    """A card with its latest market price."""

    id: str
    name: str
    price: Price


# RULE 2. Group code by responsibility
#
# Put request handling in transport.py so maintainers know where to find
# it. A folder called internal/ would tell them little about its contents.
# The local export list tells other SDK modules what they can import.
# The root omits transport, so EUs have no supported path to send_request.
#
# scrydex/transport.py
#     __all__ = ("send_request", "RETRY_STATUSES")
def send_request(card_id: str) -> dict:
    """Return a sample response for a known card.

    Raises
    ------
    NotFoundError
        If the sample data has no matching ID.
    """
    cards = {
        "sv1-1": {"id": "sv1-1", "name": "Sprigatito", "prices": {"market": 0.25}},
        "sv1-2": {"id": "sv1-2", "name": "Floragato", "prices": {"market": 0.30}},
    }
    if card_id not in cards:
        raise NotFoundError(card_id)
    return cards[card_id]


# RULE 3. Give backend classes and module functions plain names
#
# Use Paginator even when only the SDK builds one. Leaving it out of the
# root exports keeps the pagination strategy free to change. The same
# reasoning applies to send_request above.
#
# Inside Paginator, the client calls pages() but leaves _ids to its owner.
# A backend class can have an interface for other maintainers.
#
# scrydex/pagination.py
class Paginator:
    """Groups card IDs into pages of two."""

    def __init__(self, ids: list[str]) -> None:
        self._ids = ids

    def pages(self) -> Iterator[list[str]]:
        """Yield each page in input order."""
        for start in range(0, len(self._ids), 2):
            yield self._ids[start : start + 2]


# RULE 4. Choose member names by who may use them
#
# Keep EU operations plain. Use one LU for backing state, owner-only
# helpers and hooks reserved for SDK subclasses. Document which hooks
# subclasses may override. An LU alone gives no permission to override.
# Give an extension point intended for EU subclasses a plain name.
#
# scrydex/client.py
# EUs can import this default or supply timeout by keyword (Rule 8).
DEFAULT_TIMEOUT = 30.0
"""Sample request timeout in seconds."""


@dataclass
class ScrydexClient:
    """An offline client with a timeout in seconds and a lookup counter."""

    timeout: float = DEFAULT_TIMEOUT
    # A lookup count is runtime state. Exclude it from construction,
    # display and equality. An LU alone changes none of those defaults.
    _requests: int = field(default=0, init=False, repr=False, compare=False)

    # EUs may read the count through requests. Only the client updates it.
    @property
    def requests(self) -> int:
        """Return the number of attempted lookups, including misses."""
        return self._requests

    # EUs call get_card() and iter_cards() on the exported client.
    # Neither method needs its own entry in the package export list.
    def get_card(self, card_id: str) -> Card:
        """Return the matching card.

        Raises
        ------
        NotFoundError
            If the sample data has no matching ID.
        """
        self._count_request()
        raw = self._on_response(send_request(card_id))
        return parse_card(raw)

    def iter_cards(self, card_ids: list[str]) -> Iterator[Card]:
        """Yield cards in input order.

        Raises
        ------
        NotFoundError
            When iteration reaches an unknown ID.
        """
        for page in Paginator(card_ids).pages():
            for card_id in page:
                yield self.get_card(card_id)

    # Owner-only helper. Overriding it could change what counts as a
    # request, so SDK subclasses should leave it alone.
    def _count_request(self) -> None:
        self._requests += 1

    def _on_response(self, raw: dict) -> dict:
        """Return the payload for parsing. SDK subclasses may normalize it."""
        return raw


# This SDK subclass overrides the documented hook. It inherits get_card()
# so it can change the payload without taking over request counting.
class UppercaseClient(ScrydexClient):
    """A backend variant that displays card names in uppercase."""

    def _on_response(self, raw: dict) -> dict:
        return {**raw, "name": raw["name"].upper()}


# RULE 5. Extract shared logic without adding a public client method
#
# Suppose ScrydexClient._parse_price() starts out as a private helper.
# Once SetsAPI needs it too, move it into parsing.py. Dropping the LU on
# the client would promise EUs a new method just to serve a sibling.
#
# Follow the two calls below. parse_card() needs a complete model and
# cheapest_price() needs only the price. Both use the same conversion.
#
# scrydex/parsing.py
#     __all__ = ("parse_price", "parse_card")
def parse_price(raw: dict) -> Price:
    """Read the market price from a card payload."""
    return Price(market=raw["prices"]["market"])


def parse_card(raw: dict) -> Card:
    """Build a card from a sample response."""
    return Card(id=raw["id"], name=raw["name"], price=parse_price(raw))


# scrydex/sets.py
class SetsAPI:
    """Backend price comparisons across cards in a set."""

    def cheapest_price(self, raw_cards: list[dict]) -> Price:
        """Return the lowest market price in a nonempty set."""
        return min(map(parse_price, raw_cards), key=lambda price: price.market)


# RULE 6. Use one LU for privacy and keep Python protocol names intact
#
# Writing self.__cards here would mangle the name to _CardBatch__cards.
# That makes subclass collisions less likely but still allows access.
# Use _cards for ordinary backing state.
#
# Python looks up __iter__ when a for loop consumes a batch. Keep both
# pairs of underscores so the loop works without exposing the list.
#
# scrydex/pagination.py
class CardBatch:
    """An iterable collection of cards."""

    def __init__(self, cards: list[Card]) -> None:
        self._cards = cards

    def __iter__(self) -> Iterator[Card]:
        return iter(self._cards)


# RULE 7. Let tests inspect internals without expanding the public API
#
# Use supported operations to test what EUs can rely on. Reach into
# private state only when testing an implementation detail directly.
#
# tests/test_surface.py
# Keep the expected names independent of __all__. Otherwise, removing
# an export would also remove the evidence that it was promised.
def test_exports() -> None:
    """Check the promised paths independently of the current export lists."""
    expected = {
        "ScrydexClient", "ScrydexException", "NotFoundError", "DEFAULT_TIMEOUT",
        "Card", "Price", "pokemon", "lorcana",
    }
    assert set(__all__) == expected
    assert len(__all__) == len(expected)
    assert expected <= globals().keys()
    for game in (pokemon, lorcana):
        assert game.__all__ == ("Rarity",)
        assert game.Rarity.COMMON.name == "COMMON"
    assert pokemon.Rarity is not lorcana.Rarity
    assert pokemon.Rarity.COMMON != lorcana.Rarity.COMMON


# tests/test_client.py
# An EU can check whether a miss counts by reading client.requests.
def test_client() -> None:
    """Check supported operations using only the client interface."""
    client = ScrydexClient(timeout=5)
    cards = list(client.iter_cards(["sv1-1", "sv1-2", "sv1-1"]))
    assert [card.name for card in cards] == ["Sprigatito", "Floragato", "Sprigatito"]
    assert cards[0].price == Price(0.25)
    try:
        client.get_card(card_id="missing")
    except NotFoundError as error:
        assert isinstance(error, ScrydexException)
    else:
        raise AssertionError("Expected NotFoundError")
    assert client.requests == 4


# tests/test_backend.py
# A maintainer can isolate _count_request() without making it public.
# Check asdict() too. It includes fields hidden from the constructor
# and repr, so choose fields explicitly when publishing a payload.
def test_backend() -> None:
    """Exercise internal helpers without widening the client interface."""
    client = UppercaseClient()
    client._count_request()
    assert client._requests == 1
    assert "_requests" not in signature(ScrydexClient).parameters
    assert "_requests" not in repr(client)
    assert asdict(client)["_requests"] == 1
    assert client.get_card("sv1-1").name == "SPRIGATITO"
    raw = [send_request("sv1-2"), send_request("sv1-1")]
    batch = CardBatch([parse_card(item) for item in raw])
    assert [card.price for card in batch] == [Price(0.30), Price(0.25)]
    assert SetsAPI().cheapest_price(raw) == parse_price(raw[1])


# RULE 8. Decide who may read or override each constant
#
# Module constants take plain names. Export DEFAULT_TIMEOUT so EUs can
# reuse the default. Keep RETRY_STATUSES in transport.py so the SDK can
# change its retry policy without promising a fixed set of status codes.
#
# scrydex/transport.py
RETRY_STATUSES = frozenset({429, 502, 503})
"""HTTP statuses eligible for another attempt."""


# scrydex/ratelimit.py
# Apply Rule 4 to class constants. Both limits are internal, but only
# the request rate is a documented override point for SDK subclasses.
# A limit intended for EUs to read or override would have a plain name.
class RateLimiter:
    """A backend request budget for a fixed time window."""

    _REQUESTS_PER_SECOND = 10
    """Requests per second, overridable by SDK subclasses."""

    _BURST_WINDOW = 2
    """Window in seconds owned by the base class."""

    def budget(self) -> int:
        """Return the request count for one window."""
        return self._REQUESTS_PER_SECOND * self._BURST_WINDOW


class BulkRateLimiter(RateLimiter):
    """A higher request allowance for bulk operations."""

    # Keep the inherited spelling so budget() picks up the new rate.
    # The base class still owns the duration of the window.
    _REQUESTS_PER_SECOND = 50


def test_constants() -> None:
    """Check the client default and the SDK override point."""
    assert ScrydexClient().timeout == DEFAULT_TIMEOUT
    assert RateLimiter().budget() == 20
    assert BulkRateLimiter().budget() == 100


# Demo. Run python playground.py to check the examples and see their output.
if __name__ == "__main__":
    test_exports()
    test_client()
    test_backend()
    test_constants()
    print("All four checks passed.")
    print("Root exports", __all__)
    for namespace in (pokemon, lorcana):
        print(namespace.__name__, namespace.__all__)
    for card in ScrydexClient().iter_cards(["sv1-1", "sv1-2"]):
        print(f"{card.name:<12} ${card.price.market:.2f}")
    print("Requests per window", RateLimiter().budget(), BulkRateLimiter().budget())
