"""The harness of docs/reference/testing.md.

One rule: tests do not spend credits. The autouse ``no_network`` fixture is
what enforces it — a mismarked test does not quietly send, it fails loudly
and names itself. Skipping the ``live`` tier alone would not do that, which
is why the block and the skip are the same fixture.

The three tiers are the directories plus two markers. ``unit`` is unmarked,
``replay`` is applied by directory below so a file cannot be in the tier by
accident or out of it by omission, and ``live`` is declared per test with
what it costs. ``drift`` is **not** a fourth tier: a drift test carries
``live`` as well, because the block lets a request through on one condition
and that condition is the ``live`` marker plus ``--live``. ``drift`` selects
within the live tier rather than sitting beside it.

testing.md's fixture table is all here. One name differs: its ``cache_db``
is the corpus-backed database, and that name was taken in stage 4 by the
empty one fifty tests already use, so the corpus-backed one is
``replay_cache``.

``tests/`` is not a package, so ``corpus`` and this module import as
top-level names. Nothing here imports from ``scripts/``: ``.gitignore``
excludes that directory, so a clone has the suite and not the scripts, and
a conftest that needed one would not collect in CI (Open Question 27).
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any, Callable, Iterator

import httpx
import pytest

import archive.tests.fixture_corpus as fixture_corpus
from scrydex_v1 import Scrydex
from scrydex_v1.cache import CacheConfig, CacheTier
from scrydex_v1.cache.sqlite import sqlite

FIXTURES = fixture_corpus.FIXTURES

# A credential no test may rely on and no account will ever accept. Every
# offline client is built with it explicitly, so a developer's own
# SCRYDEX_* variables and the repository's .env cannot decide what the
# free tiers measure.
SENTINEL = "SENTINEL-KEY-DO-NOT-PRINT"


class BlockedRequest(RuntimeError):
    """A test tried to reach the network. The request was not sent."""


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--live",
        action="store_true",
        default=False,
        help="allow tests marked live to reach the real API, and spend credits",
    )
    parser.addoption(
        "--credits",
        type=int,
        default=0,
        help="the credit budget this session may spend; live tests declare against it",
    )


def pytest_collection_modifyitems(
    config: pytest.Config, items: list[pytest.Item]
) -> None:
    """Mark the replay tier by directory, then price the session.

    Marking by directory rather than per file is what makes ``-m replay``
    trustworthy: a new file under ``tests/replay/`` is in the tier the
    moment it exists, and a unit test cannot wander into it by copying a
    ``pytestmark`` line.
    """
    for item in items:
        if "replay" in item.path.parts:
            item.add_marker(pytest.mark.replay)

    # Refuse to start a session that declares more than --credits allows.
    if not config.getoption("--live"):
        return
    declared = sum(
        marker.kwargs.get("credits", 0)
        for item in items
        for marker in item.iter_markers("live")
    )
    budget: int = config.getoption("--credits")
    if declared > budget:
        raise pytest.UsageError(
            f"this session declares {declared} credits and --credits is {budget}"
        )


@pytest.fixture
def anyio_backend() -> str:
    """anyio's plugin comes free with a runtime dependency. asyncio only."""
    return "asyncio"


# --- the credit ledger -----------------------------------------------------


class CreditLedger:
    """What each live test declared, against what it actually sent.

    ``--credits`` is checked at collection, before anything runs, and is
    the gate that stops a session starting. This is the other half: a test
    whose declaration turns out to be wrong fails, so a wrong declaration
    is found once rather than every month.

    ponytail: spend is counted as requests sent, which is credits only
    while every endpoint v1.0 ships costs one. price_history costs three
    (usage.md) and does not ship (D-12); the day it does, this multiplies
    by the resource's own ``credits`` declaration instead.
    """

    def __init__(self) -> None:
        self.rows: list[tuple[str, int, int]] = []

    def settle(self, nodeid: str, declared: int, sent: int) -> None:
        self.rows.append((nodeid, declared, sent))
        if sent > declared:
            raise AssertionError(
                f"{nodeid} declared {declared} credit(s) and sent {sent} "
                f"request(s). Correct the declaration or the test."
            )

    def report(self) -> list[str]:
        lines = [
            f"  {nodeid}: declared {declared}, sent {sent}"
            for nodeid, declared, sent in self.rows
        ]
        declared = sum(row[1] for row in self.rows)
        sent = sum(row[2] for row in self.rows)
        return [*lines, f"  total: declared {declared}, sent {sent}"]


# Session-local, and the terminal summary hook needs it without a fixture.
LEDGER = CreditLedger()


def _meter(monkeypatch: pytest.MonkeyPatch) -> Callable[[], int]:
    """Count what the real transport sends, and return the count on demand."""
    original = httpx.AsyncHTTPTransport.handle_async_request
    count = 0

    async def counted(self: Any, outgoing: httpx.Request) -> httpx.Response:
        nonlocal count
        count += 1
        return await original(self, outgoing)

    monkeypatch.setattr(
        httpx.AsyncHTTPTransport, "handle_async_request", counted, raising=True
    )
    return lambda: count


def pytest_terminal_summary(terminalreporter: Any) -> None:
    if LEDGER.rows:
        terminalreporter.write_sep("-", "credits")
        for line in LEDGER.report():
            terminalreporter.write_line(line)


@pytest.fixture(scope="session")
def credit_ledger() -> CreditLedger:
    """The ledger itself, for the one test that drives it directly."""
    return LEDGER


@pytest.fixture(autouse=True)
def no_network(
    request: pytest.FixtureRequest,
    pytestconfig: pytest.Config,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[None]:
    """The block, the skip and the meter, which are one decision each way.

    A live test under ``--live`` is the only case that reaches the network,
    and it is metered on the way out: the same monkeypatch that refuses the
    send everywhere else counts it here, which is why there is one fixture
    and not three.
    """
    live = request.node.get_closest_marker("live")
    if live is not None and pytestconfig.getoption("--live"):
        sent = _meter(monkeypatch)
        yield
        LEDGER.settle(request.node.nodeid, live.kwargs.get("credits", 0), sent())
        return

    def blocked(self: Any, outgoing: httpx.Request) -> httpx.Response:
        raise BlockedRequest(
            f"{request.node.nodeid} tried to send "
            f"{outgoing.method} {outgoing.url.copy_with(query=None)}"
        )

    # The block goes on *before* the skip, so a live test without the flag
    # is both — which is what testing.md asks for and what the skip alone
    # would not give. The skip is the courtesy; the block is the guarantee,
    # and it survives anything that ever bypasses the skip.
    monkeypatch.setattr(
        httpx.AsyncHTTPTransport, "handle_async_request", blocked, raising=True
    )
    if live is not None:
        pytest.skip("live tests need --live")
    yield


@pytest.fixture
def cache_db(tmp_path: Path) -> Path:
    """An empty throwaway cache database, created through the real backend.

    testing.md's ``cache_db`` is the corpus-backed one; see
    ``replay_cache``. This one is empty and the test fills it, which is
    what fifty tests across stages 4 to 8 already expect of the name.
    """
    path = tmp_path / "cache" / "scrydex.db"
    sqlite.connect(path).close()
    return path


@pytest.fixture
def mock_api() -> Callable[..., httpx.MockTransport]:
    """A factory serving a script of responses and exceptions, in order.

    This sits *below* the SDK transport, so an offline test exercises the
    real request path. testing.md's ``fake_transport``, which stands in
    *for* the transport, belongs to stages 4 to 6 and is not written here.

    The last entry repeats, so a retry test scripts ``Response(503)`` once
    rather than ``1 + max_retries`` times. Every request is recorded on
    ``transport.requests``.
    """

    def factory(*script: httpx.Response | BaseException) -> httpx.MockTransport:
        if not script:
            raise ValueError("a mock_api needs at least one scripted answer")
        remaining = list(script)
        requests: list[httpx.Request] = []

        def handle(outgoing: httpx.Request) -> httpx.Response:
            requests.append(outgoing)
            answer = remaining.pop(0) if len(remaining) > 1 else remaining[0]
            if isinstance(answer, BaseException):
                raise answer
            return answer

        transport = httpx.MockTransport(handle)
        transport.requests = requests  # type: ignore[attr-defined]
        return transport

    return factory


@pytest.fixture
def fake_transport(
    request: pytest.FixtureRequest, mock_api: Callable[..., httpx.MockTransport]
) -> httpx.MockTransport:
    """The "transport that fails if called" of the coverage table.

    testing.md describes ``fake_transport`` as recording its calls and
    returning what it is told; ``mock_api`` is that factory, and this is
    the one configuration the replay tier and the enforcement tests want
    from it — nothing is told, so anything that arrives is a failure and
    the request it tried to make is on ``.requests`` to prove what it was.
    """
    return mock_api(
        BlockedRequest(f"{request.node.nodeid} reached the transport")
    )


# --- the corpus ------------------------------------------------------------


@pytest.fixture(scope="session", name="corpus")
def corpus_entries() -> list[tuple[Path, dict[str, Any]]]:
    """Every entry in ``tests/fixtures/responses/``, loaded once.

    Session-scoped because it is 60 MB of JSON across 233 files, and
    nothing mutates it: the entries are what was paid for.
    """
    entries = list(fixture_corpus.entries())
    assert entries, "the corpus is empty; run scripts/capture.py"
    return entries


@pytest.fixture(scope="session")
def replay_cache(
    corpus: list[tuple[Path, dict[str, Any]]], tmp_path_factory: pytest.TempPathFactory
) -> Path:
    """testing.md's ``cache_db``: a throwaway database built from the corpus.

    Written through a real client rather than by hand, so a replay test
    reads rows the SDK itself wrote and a change to the schema or the key
    cannot pass here and fail in the field. Everything lands in the long
    tier, which never expires, so the database a replay run reads is as
    good today as the day the responses were paid for.

    A *client* and not a bare ``CacheManager`` because a client is what
    registers the entity projections: constructing one builds its
    resources, and a resource declares what its records project into. The
    rows a seeded cache holds are therefore the rows a seeded cache would
    really hold, entity rows and coverage included. Nothing is sent —
    construction performs no I/O and the client is never entered.
    """
    import asyncio

    path = tmp_path_factory.mktemp("replay") / "scrydex.db"

    async def build() -> None:
        client = Scrydex(
            SENTINEL, "replay-team", plan="starter", cache=CacheConfig(path=path)
        )
        try:
            for _, entry in corpus:
                key = fixture_corpus.entry_cache_key(entry)
                if key is not None:
                    await client.cache.set(
                        key, fixture_corpus.entry_payload(entry), tier=CacheTier.LONG
                    )
        finally:
            await client.close()

    asyncio.run(build())
    return path


@pytest.fixture
def replay_db(replay_cache: Path, tmp_path: Path) -> Path:
    """A private copy of it, for the one test that writes to the database."""
    path = tmp_path / "scrydex.db"
    shutil.copyfile(replay_cache, path)
    return path


@pytest.fixture
async def replay_client(
    replay_cache: Path, fake_transport: httpx.MockTransport
) -> Iterator[Scrydex]:
    """A real client on the corpus, with a transport that refuses to send.

    Not entered as a context manager, and that is the whole trick: entering
    synchronises usage, which is a request. Constructing performs no I/O,
    so a client that only ever hits the cache never needs to.
    """
    client = Scrydex(
        SENTINEL,
        "replay-team",
        plan="starter",
        cache=CacheConfig(path=replay_cache),
        transport=fake_transport,
    )
    yield client
    await client.close()


@pytest.fixture
def invalid_payload() -> Callable[[str], Any]:
    """One of the synthetic broken payloads, by file name.

    ``tests/fixtures/invalid/`` is the exception the corpus allows: a
    deliberately broken response, labelled as synthetic in the entry
    itself, because a real one cannot be relied upon to exist.
    """

    def load(name: str) -> Any:
        entry = json.loads(
            (FIXTURES / "invalid" / name).read_text(encoding="utf-8")
        )
        assert entry["synthetic"] is True, f"{name} is not labelled synthetic"
        return entry["payload"]

    return load


# --- the live tier ---------------------------------------------------------


@pytest.fixture
async def live_client(pytestconfig: pytest.Config) -> Iterator[Scrydex]:
    """A real client on the ambient credentials. Only under ``--live``.

    The skip is belt to ``no_network``'s braces: a test that asks for this
    without the flag never gets as far as building it.
    """
    if not pytestconfig.getoption("--live"):
        pytest.skip("live tests need --live")
    async with Scrydex() as client:
        yield client
