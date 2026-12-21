"""Session client, directory marker and credit limits for live requests."""
from __future__ import annotations
from typing import TYPE_CHECKING
from pathlib import Path

import pytest_asyncio
import pytest
import httpx

from scrydex.pokemon.listings import PokemonListingsResource
from scrydex.core.expansions import ExpansionsResource
from scrydex.core.products import ProductsResource
from scrydex.config.utils import get_env_fallback
from scrydex.core.cards import CardsResource
from scrydex.api import USAGE_PATH
from scrydex import (
    ScrydexConfig,
    Scrydex,
)

if TYPE_CHECKING:
    from typing import Any
    from collections.abc import (
        AsyncIterator,
        Iterator,
    )


__all__ = (
    "CreditLedger",
    "credits_for",
    "declared",
)


HERE = Path(__file__).parent

# The offline suite copies both hook files without a shared import path.
CREDITS = "--credits"
REFRESH = "--refresh-payloads"

REFRESH_MODULE = "test_refresh.py"

# Request costs follow ``docs/usage.md``.
PRICES: dict[str, int] = {
    USAGE_PATH.rsplit("/", 1)[-1]: 0,
    CardsResource.PATH:            1,
    ExpansionsResource.PATH:       1,
    ProductsResource.PATH:         1,
    PokemonListingsResource.PATH:  1,
    "price_history":               3,
    "vision":                      5,
}

UNKNOWN_COST = max(PRICES.values())
"""The highest known credit cost per request."""


def credits_for(path: str) -> int:
    """Return the last matching endpoint's credits or `UNKNOWN_COST`."""
    for segment in reversed(path.strip("/").split("/")):
        if segment in PRICES:
            return PRICES[segment]
    return UNKNOWN_COST


def declared(item: pytest.Item) -> int:
    """Return the declared credit limit or zero for an unmarked test."""
    marker = item.get_closest_marker("credits")
    return int(marker.args[0]) if marker else 0


class CreditLedger:
    """Session request counts and credit totals by test.

    Each retry counts separately. Failed requests count even when the
    account incurs no charge.

    Notes
    -----
    ``docs/usage.md`` describes billing for failed requests.
    """

    def __init__(self) -> None:
        self.requests = 0
        """Requests handed to the transport, including free requests."""

        self.credits = 0
        """Total credits charged by the ledger."""

        self.rows: list[tuple[str, int, int]] = []
        """Test IDs paired with declared and spent credits."""

        self._opened = 0

    def count(self, path: str) -> None:
        """Count one request and add its cost in credits."""
        self.requests += 1
        self.credits += credits_for(path)

    def open(self) -> None:
        """Start a test's window, before its fixtures are set up."""
        self._opened = self.credits

    def close(self, item: pytest.Item) -> tuple[str, int, int]:
        """Record and return the test ID, declared credits and spend."""
        row = (item.nodeid, declared(item), self.credits - self._opened)
        self.rows.append(row)
        return row

    @staticmethod
    def settle(row: tuple[str, int, int]) -> None:
        """Check the credit limit for a completed test.

        Raises
        ------
        `AssertionError`
            If the test spent more credits than it declared.
        """
        _, promised, spent = row
        if spent > promised:
            raise AssertionError(
                f"declared {promised} credit(s) and spent {spent}. "
                "Correct the declaration or the test.",
            )


LEDGER = CreditLedger()


@pytest.fixture
def ledger() -> CreditLedger:
    """Return the session ledger."""
    return LEDGER


def pytest_ignore_collect(collection_path: Path, config: pytest.Config) -> bool | None:
    """Exclude unrequested refreshes from collection and the credit cap."""
    if collection_path.name == REFRESH_MODULE:
        return not config.getoption(REFRESH)
    return None


def pytest_collection_modifyitems(
    config: pytest.Config,
    items:  list[pytest.Item],
) -> None:
    """Mark integration tests and check their combined credit declarations.

    Raises
    ------
    `pytest.UsageError`
        If declared credits exceed the session cap.
    """
    # Pytest passes all collected items, including unit tests.
    mine = [item for item in items if HERE in item.path.parents]
    for item in mine:
        item.add_marker("integration")

    cap = config.getoption(CREDITS)
    if cap is None:
        return

    total = sum(declared(item) for item in mine)
    if total > cap:
        raise pytest.UsageError(
            f"this session declares {total} credits and {CREDITS} is "
            f"{cap}. Nothing was sent.",
        )


def pytest_sessionstart(session: pytest.Session) -> None:
    """Count transport requests until session cleanup."""
    original = httpx.AsyncHTTPTransport.handle_async_request

    async def counted(
        self:    httpx.AsyncHTTPTransport,
        request: httpx.Request,
        **kwargs: Any,
    ) -> httpx.Response:
        """Charge the request before forwarding it to the transport."""
        # Headers can contain credentials.
        count = LEDGER.count
        path  = request.url.path
        count(path)
        return await original(self, request, **kwargs)

    session.config.add_cleanup(
        lambda: setattr(
            httpx.AsyncHTTPTransport, "handle_async_request", original,
        ),
    )
    httpx.AsyncHTTPTransport.handle_async_request = counted  # type: ignore[method-assign]


@pytest.hookimpl(wrapper=True)
def pytest_runtest_setup(item: pytest.Item) -> Iterator[None]:
    """Include fixture requests in the test's credit count."""
    LEDGER.open()
    return (yield)


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item: pytest.Item) -> Iterator[None]:
    """Record spending even on failure and check the limit on success."""
    try:
        result = yield
    finally:
        row = LEDGER.close(item)
    LEDGER.settle(row)
    return result


def pytest_terminal_summary(terminalreporter: Any) -> None:
    """Report per-test and total spending when any rows exist."""
    if not LEDGER.rows:
        return

    terminalreporter.write_sep("=", "credits")
    for nodeid, promised, spent in LEDGER.rows:
        terminalreporter.write_line(
            f"  {spent:>3} spent / {promised:>3} declared  {nodeid}",
        )
    terminalreporter.write_line(
        f"  {LEDGER.credits:>3} credits over {LEDGER.requests} request(s)",
    )


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def scrydex(tmp_path_factory: pytest.TempPathFactory) -> AsyncIterator[Scrydex]:
    """Yield one client with a fresh cache for the session.

    Tests share the session event loop. Startup reads account usage.
    Skip if either credential is missing.
    """
    # Match the configuration lookup, including the working directory's .env.
    if not (
        get_env_fallback("SCRYDEX_API_KEY") and get_env_fallback("SCRYDEX_TEAM_ID")
    ):
        pytest.skip(
            "SCRYDEX_API_KEY and SCRYDEX_TEAM_ID are set neither in the "
            "environment nor in a .env in the directory pytest was run from",
        )

    db = tmp_path_factory.mktemp("scrydex-integration") / "cache.db"
    async with Scrydex(ScrydexConfig(storage={"db_path": db})) as client:
        yield client
