"""
sketch.py — Naming visibility conventions, one rule at a time.

Each section is one rule from naming-visibility.md: the rule, then a short
example. A `# lives in:` comment marks the real file each piece would sit in.

    RULE 1  The public surface is scrydex.__all__
    RULE 2  Directories organize by domain, not by visibility
    RULE 3  Classes never take an LU
    RULE 4  LU is reserved for class internals
    RULE 5  Shared private logic gets extracted, not promoted
    RULE 6  No double-underscore name mangling
    RULE 7  Tests may access anything
    RULE 8  Constants

Reference layout:
- This is an example layout to provide examples. DO NOT use 
that as an official layout plan for the SDK source code.

    scrydex/
    ├── __init__.py          # __all__
    ├── client.py            # ScrydexClient, DEFAULT_TIMEOUT
    ├── models.py            # Card, Price
    ├── exceptions.py        # ScrydexError, NotFoundError
    ├── transport/
    │   ├── auth.py          # build_headers
    │   ├── http.py          # send_request, BASE_URL, RETRY_STATUSES
    │   └── ratelimit.py     # RateLimiter, BulkRateLimiter
    ├── parsing.py           # parse_price, parse_card
    └── pagination.py        # Paginator

Run it: `python sketch.py`
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterator


# =============================================================================
# RULE 1 — The public surface is scrydex.__all__
# =============================================================================
# Only names importable directly from `scrydex` are public. If it isn't in
# __all__, it isn't public, however it's spelled.
#
# Anything an EU receives, catches, or passes in must be listed here, even
# if they never construct it themselves.
#
#     from scrydex import ScrydexClient                   → supported
#     from scrydex.client import ScrydexClient            → works, use top-level
#     from scrydex.transport.auth import build_headers    → works, no guarantees

# lives in: scrydex/__init__.py
__all__ = (
    "DEFAULT_TIMEOUT",
    "ScrydexClient",
    "Card",
    "Price",
    "ScrydexError",
    "NotFoundError",
)


# lives in: scrydex/models.py — EUs receive these, so they're exported
@dataclass(frozen=True)
class Price:
    market: float
    currency: str = "USD"


@dataclass(frozen=True)
class Card:
    id: str
    name: str
    price: Price


# lives in: scrydex/exceptions.py — EUs catch these, so they're exported
class ScrydexError(Exception):
    """Base error for the SDK."""


class NotFoundError(ScrydexError):
    """Raised when a card or set doesn't exist."""


# =============================================================================
# RULE 2 — Directories organize by domain, not by visibility
# =============================================================================
# Packages and modules are named for what they do (transport/, parsing.py),
# never for who may use them. No internal/, backend/, or core/ catch-alls.
#
# Public and backend code sit side by side. Nothing below is backend because
# of its path; it's backend because scrydex/__init__.py doesn't export it.
# Each module still defines its own __all__ for the rest of the package.

# lives in: scrydex/transport/auth.py      __all__ = ["build_headers"]
def build_headers(api_key: str, team_id: str) -> dict[str, str]:
    return {"X-Api-Key": api_key, "X-Team-ID": team_id}


# lives in: scrydex/transport/http.py      __all__ = ["send_request", ...]
def send_request(path: str, headers: dict[str, str]) -> dict:
    """Fake transport so the sketch runs."""
    fake_db = {
        "/cards/sv1-1": {"id": "sv1-1", "name": "Sprigatito", "prices": {"market": 0.25}},
        "/cards/sv1-2": {"id": "sv1-2", "name": "Floragato", "prices": {"market": 0.30}},
    }
    if path not in fake_db:
        raise NotFoundError(path)
    return fake_db[path]


# =============================================================================
# RULE 3 — Classes never take an LU
# =============================================================================
# A class is an interface for its methods. Public vs backend is decided by
# __all__ (Rule 1), never by the class name.
#
#     class Paginator: ...      ✓
#     class _Paginator: ...     ✗

# lives in: scrydex/pagination.py          (backend — not in scrydex.__all__)
class Paginator:
    def __init__(self, ids: list[str], page_size: int = 1) -> None:
        self._ids = ids
        self._page_size = page_size

    def pages(self) -> Iterator[list[str]]:
        for start in range(0, len(self._ids), self._page_size):
            yield self._ids[start:start + self._page_size]


# =============================================================================
# RULE 4 — LU is reserved for class internals
# =============================================================================
# Inside a class, a single LU marks only:
#   - class-private methods   (called only by this class)
#   - backing attributes      (state behind a property or managed by the class)
#   - subclass hooks          (overridden by subclasses, not called by EUs)
# EU-facing methods and attributes never take an LU.

# lives in: scrydex/client.py
class ScrydexClient:
    def __init__(self, api_key: str, team_id: str) -> None:
        self._api_key = api_key                 # backing attribute → LU
        self._team_id = team_id                 # backing attribute → LU
        self._headers: dict | None = None       # backing attribute → LU

    # --- EU-facing → no LU ---------------------------------------------------

    @property
    def headers(self) -> dict[str, str]:
        if self._headers is None:
            self._headers = self._build_auth()
        return self._headers

    def get_card(self, card_id: str) -> Card:
        raw = self._on_response(send_request(f"/cards/{card_id}", self.headers))
        return parse_card(raw)

    def iter_cards(self, card_ids: list[str]) -> Iterator[Card]:
        for page in Paginator(card_ids).pages():
            for card_id in page:
                yield self.get_card(card_id)

    # --- Class-private → LU --------------------------------------------------

    def _build_auth(self) -> dict[str, str]:
        return build_headers(self._api_key, self._team_id)

    # --- Subclass hook → LU --------------------------------------------------

    def _on_response(self, raw: dict) -> dict:
        """Override to inspect raw responses. EUs never call it."""
        return raw


# =============================================================================
# RULE 5 — Shared private logic gets extracted, not promoted
# =============================================================================
# If a class-private method is needed by another class, don't drop its LU
# and make it a public method. Move the logic into a function in the module
# for its domain, and have both classes call that.
#
#   Before:  CardsAPI._parse_price()   ← SetsAPI now needs it too
#   After:   parsing.parse_price()     ← both call this

# lives in: scrydex/parsing.py             __all__ = ["parse_price", "parse_card"]
def parse_price(raw: dict) -> Price:
    return Price(market=raw["prices"]["market"])


def parse_card(raw: dict) -> Card:
    return Card(id=raw["id"], name=raw["name"], price=parse_price(raw))


# lives in: scrydex/sets.py — second consumer, the reason parse_price was extracted
class SetsAPI:
    def cheapest_price(self, raw_cards: list[dict]) -> Price:
        return min((parse_price(raw) for raw in raw_cards), key=lambda p: p.market)


# =============================================================================
# RULE 6 — No double-underscore name mangling
# =============================================================================
# `__name` triggers name mangling, which exists to avoid name clashes in
# subclasses, not for privacy. It renames the attribute behind your back,
# which makes debugging and testing harder. A single LU is enough.
# (Dunder methods like __init__ and __repr__ are unaffected.)

class MangledExample:
    def __init__(self) -> None:
        self.__token = "secret"     # ✗ actually stored as _MangledExample__token
        self._token = "secret"      # ✓ stored as _token


# =============================================================================
# RULE 7 — Tests may access anything
# =============================================================================
# Tests can import backend modules and call LU members directly. Never make
# something public just so it can be tested.

# lives in: tests/test_client.py
def test_build_auth_private_method() -> None:
    client = ScrydexClient("key", "team")
    assert client._build_auth() == {"X-Api-Key": "key", "X-Team-ID": "team"}


# lives in: tests/test_parsing.py
def test_parse_price_backend() -> None:
    assert parse_price({"prices": {"market": 1.5}}).market == 1.5


# =============================================================================
# RULE 8 — Constants
# =============================================================================
# Module constants: never an LU. EU visibility is controlled by __all__.
#   Decide on purpose whether each one is exported. Constants are the easiest
#   names for EUs to depend on by accident.
#
# Class constants:
#   read only by its own class        → LU
#   overridden by subclasses          → no LU
#   read or passed in by EUs          → no LU
#   needed by an unrelated class      → extract to a module constant (Rule 5)

# lives in: scrydex/client.py — public, so it's in scrydex.__all__
DEFAULT_TIMEOUT = 30.0

# lives in: scrydex/transport/http.py — backend, not in scrydex.__all__
BASE_URL = "https://api.scrydex.com"
RETRY_STATUSES = frozenset({429, 502, 503})


# lives in: scrydex/transport/ratelimit.py
class RateLimiter:
    REQUESTS_PER_SECOND = 10    # subclasses override it → no LU
    _BURST_WINDOW = 1.0         # only RateLimiter reads it → LU

    def budget(self) -> float:
        return self.REQUESTS_PER_SECOND * self._BURST_WINDOW

    def _adjust_budget(self) -> None:
        pass

class BulkRateLimiter(RateLimiter):
    REQUESTS_PER_SECOND = 50    # the override — why the parent's constant has no LU
    _WINDOW_ADJUSTMENT = 10 # Accepted absolute class specifc constant if warrented
    
    def budget(self) -> float: # Accepted overriding surface method
        return super().budget() * self._WINDOW_ADJUSTMENT
    
    def _adjust_budget(self): # Unaccepted overriding private method
        return super()._adjust_budget()
    
# =============================================================================
# Demo — how each audience sees the code
# =============================================================================

if __name__ == "__main__":
    print("End user — only names in __all__:")
    client = ScrydexClient(api_key="abc", team_id="xyz")
    for card in client.iter_cards(["sv1-1", "sv1-2"]):
        print(f"  {card.name:<12} ${card.price.market:.2f}")
    try:
        client.get_card("nope")
    except ScrydexError as exc:
        print(f"  caught {type(exc).__name__}: {exc}")
    print(f"  DEFAULT_TIMEOUT = {DEFAULT_TIMEOUT}")

    print("\nMaintainer — backend used directly, no underscores in the way:")
    print(f"  build_headers('k', 't')     -> {build_headers('k', 't')}")
    print(f"  Paginator(page_size=2)      -> {list(Paginator(['a', 'b', 'c'], page_size=2).pages())}")
    print(f"  BASE_URL                    -> {BASE_URL}")

    print("\nRule 5 — one extracted function, two consumers:")
    raw = [send_request("/cards/sv1-1", {}), send_request("/cards/sv1-2", {})]
    print(f"  parse_card (client)         -> {parse_card(raw[0]).price}")
    print(f"  SetsAPI.cheapest_price      -> {SetsAPI().cheapest_price(raw)}")

    print("\nRule 6 — what name mangling actually does:")
    print(f"  attributes stored           -> {sorted(vars(MangledExample()))}")

    print("\nRule 7 — tests reach private members:")
    test_build_auth_private_method()
    test_parse_price_backend()
    print("  all passed")

    print("\nRule 8 — class constants:")
    print(f"  RateLimiter().budget()      -> {RateLimiter().budget()}")
    print(f"  BulkRateLimiter().budget()  -> {BulkRateLimiter().budget()}  (overrides REQUESTS_PER_SECOND)")

    print(f"\nPublic surface: {__all__}")