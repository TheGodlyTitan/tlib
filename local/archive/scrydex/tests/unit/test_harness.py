"""The network block of docs/reference/testing.md, tested on itself.

Without this, one mismarked test in a loop is a month of credits. So the
block gets the same treatment as the code it protects.

Stage 9 added the rest of the harness and the same treatment with it: the
ledger that fails a live test for spending more than it declared, and the
proof that a live test without ``--live`` is blocked *as well as* skipped
rather than one or the other.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterator

import httpx
import pytest

# tests/ is not a package, so the root conftest imports as ``conftest``.
import archive.tests.conftest as conftest
from archive.tests.conftest import BlockedRequest, CreditLedger

pytestmark = pytest.mark.anyio


async def test_a_real_send_is_blocked_and_names_the_test() -> None:
    async with httpx.AsyncClient(base_url="https://api.scrydex.com") as client:
        with pytest.raises(BlockedRequest) as caught:
            await client.get("/pokemon/v1/cards/sv1-1")
    assert "test_a_real_send_is_blocked_and_names_the_test" in str(caught.value)


async def test_a_scripted_send_still_works_under_the_block(mock_api) -> None:
    transport = mock_api(httpx.Response(200, json={"ok": True}))
    async with httpx.AsyncClient(transport=transport) as client:
        response = await client.get("https://api.scrydex.com/anything")
    assert response.json() == {"ok": True}
    assert len(transport.requests) == 1


async def test_the_script_repeats_its_last_answer(mock_api) -> None:
    transport = mock_api(httpx.Response(503), httpx.Response(200, json={}))
    async with httpx.AsyncClient(transport=transport) as client:
        first = await client.get("https://api.scrydex.com/a")
        second = await client.get("https://api.scrydex.com/a")
        third = await client.get("https://api.scrydex.com/a")
    assert [first.status_code, second.status_code, third.status_code] == [503, 200, 200]
    assert len(transport.requests) == 3


async def test_a_scripted_exception_is_raised(mock_api) -> None:
    transport = mock_api(httpx.ConnectError("no route"))
    async with httpx.AsyncClient(transport=transport) as client:
        with pytest.raises(httpx.ConnectError):
            await client.get("https://api.scrydex.com/a")


@pytest.mark.live(credits=0)
async def test_a_live_test_is_skipped_without_the_flag() -> None:
    raise AssertionError("this body must not run without --live")


# --- skipped *and* blocked -------------------------------------------------


class _Marker:
    kwargs = {"credits": 1}


class _Node:
    nodeid = "tests/pretend/test_mismarked.py::test_pretend"

    def get_closest_marker(self, name: str) -> object | None:
        return _Marker() if name == "live" else None


class _Request:
    node = _Node()


class _Config:
    def getoption(self, name: str) -> bool:
        assert name == "--live"
        return False


def test_a_live_test_without_the_flag_is_blocked_before_it_is_skipped(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Stage 9's third exit criterion, which asks for both and not either.

    The fixture is driven directly, because the thing being checked is the
    *order* of two statements inside it and a skipped test cannot assert
    anything about itself. A live test under a run with no ``--live`` has
    to leave the transport patched on its way to the skip: if it did not,
    removing the skip one day would open the network rather than fail.
    """
    # ``@pytest.fixture`` refuses a direct call; the function it wrapped is
    # what is under test here.
    fixture = conftest.no_network.__wrapped__
    generator = fixture(_Request(), _Config(), monkeypatch)

    with pytest.raises(BaseException) as caught:
        next(generator)
    assert caught.typename == "Skipped", caught.typename

    # Skipped, and blocked: the handler left in place refuses, and names
    # the test it refused for.
    installed = httpx.AsyncHTTPTransport.handle_async_request
    with pytest.raises(BlockedRequest) as refused:
        installed(None, httpx.Request("GET", "https://api.scrydex.com/x"))
    assert _Node.nodeid in str(refused.value)


# --- the credit ledger -----------------------------------------------------


def test_a_test_that_spends_what_it_declared_is_recorded_and_passes() -> None:
    ledger = CreditLedger()
    ledger.settle("tests/live/test_x.py::test_x", 4, 1)
    assert ledger.rows == [("tests/live/test_x.py::test_x", 4, 1)]
    assert "declared 4, sent 1" in "\n".join(ledger.report())


def test_a_test_that_spends_more_than_it_declared_fails() -> None:
    """Stage 9's fourth exit criterion, second half.

    The first half — a session whose declarations exceed ``--credits``
    refuses to start — is ``pytest_collection_modifyitems`` raising
    ``UsageError`` before anything runs, and cannot be driven from inside
    a session that already started.
    """
    ledger = CreditLedger()
    with pytest.raises(AssertionError) as caught:
        ledger.settle("tests/live/test_x.py::test_x", 1, 3)
    assert "declared 1 credit(s) and sent 3 request(s)" in str(caught.value)
    # Recorded regardless, so the summary reports what actually happened.
    assert ledger.rows == [("tests/live/test_x.py::test_x", 1, 3)]


class _Item:
    """Enough of a pytest item for the collection hook: a path and markers."""

    def __init__(self, credits: int) -> None:
        self.path = Path("tests") / "live" / "test_x.py"
        self.markers = [type("_M", (), {"kwargs": {"credits": credits}})()]
        self.added: list[object] = []

    def iter_markers(self, name: str) -> Iterator[Any]:
        assert name == "live"
        yield from self.markers

    def add_marker(self, marker: object) -> None:
        self.added.append(marker)


class _LiveConfig:
    def __init__(self, budget: int) -> None:
        self.budget = budget

    def getoption(self, name: str) -> Any:
        return True if name == "--live" else self.budget


def test_the_session_is_refused_when_the_declarations_exceed_the_budget() -> None:
    """Stage 9's fourth exit criterion, first half: it refuses to start."""
    items = [_Item(30), _Item(30)]
    with pytest.raises(pytest.UsageError) as caught:
        conftest.pytest_collection_modifyitems(_LiveConfig(50), items)  # type: ignore[arg-type]
    assert "declares 60 credits and --credits is 50" in str(caught.value)


def test_a_session_inside_its_budget_starts() -> None:
    items = [_Item(30), _Item(20)]
    conftest.pytest_collection_modifyitems(_LiveConfig(50), items)  # type: ignore[arg-type]


def test_the_replay_marker_is_applied_by_directory() -> None:
    """A file under tests/replay/ is in the tier because of where it is."""
    inside, outside = _Item(0), _Item(0)
    inside.path = Path("tests") / "replay" / "test_models.py"
    conftest.pytest_collection_modifyitems(_LiveConfig(0), [inside, outside])  # type: ignore[arg-type]
    assert len(inside.added) == 1
    assert outside.added == []
