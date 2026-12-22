"""Covers the page walk an operation declares, in both execution modes."""
from __future__ import annotations
from pathlib import Path
from types import ModuleType, SimpleNamespace
import asyncio
import inspect

import pytest

from endpoint import (
    RequestValidationError,
    DefinitionError,
    PaginationError,
    RequestOptions,
    BearerAuth,
)
from endpoint.testing import AsyncMockTransport, MockTransport, Route
from endpoint.twin import write_twin

import listings as awaited


blocking = ModuleType("blocking_listings")
exec(write_twin(
    Path(awaited.__file__).read_text(encoding="utf-8"), "listings.py",
), blocking.__dict__)


@pytest.fixture(params=["blocking", "awaited"])
def api(request):
    """Return ``items``, its transport and a runner for one mode's walk."""
    is_async  = request.param == "awaited"
    module    = awaited if is_async else blocking
    transport = AsyncMockTransport() if is_async else MockTransport()
    client    = (awaited.AsyncApi if is_async else blocking.Api)(
        transport=transport, auth=BearerAuth("t0ken"),
    )

    def run(helper, *args, **kwargs):
        result = helper(*args, **kwargs)
        return asyncio.run(result) if is_async else result

    def walk(listing, *args, seen=None, **kwargs):
        seen = [] if seen is None else seen
        run(module.read_all, listing, seen, *args, **kwargs)
        return seen

    return SimpleNamespace(
        ItemNotFound = module.ItemNotFound,
        transport    = transport,
        items        = client.items,
        count        = lambda *a, **k: run(module.count_all, *a, **k),
        walk         = walk,
    )


def answer(*bodies, path="/items/linked", method="GET"):
    """Return one route per body, for the same path."""
    return [Route.json(method, path, body) for body in bodies]


def names(call):
    """Return one sent request's header names in lower case."""
    return {name.lower() for name in call.headers}


# ── Repeating the Call ───────────────────────────────────────────────────────

def test_a_bare_array_is_counted_until_a_page_is_empty(api):
    api.transport.script(*answer([1], [2], [], path="/items"))
    assert api.walk(api.items.counted, "x") == [[1], [2], []]
    assert [c.query for c in api.transport.calls] == [
        (("kind", "x"), ("page", str(n))) for n in (1, 2, 3)
    ]


def test_a_comprehension_reads_the_same_pages(api):
    api.transport.script(*answer([1], [], path="/items"))
    assert api.count(api.items.counted, kind="x", page=4) == 2
    assert ("page", "5") in api.transport.last.query


def test_a_cursor_in_a_body_keeps_its_filters_but_not_its_key(api):
    api.transport.script(*answer(
        {"next": "b"}, {"next": None}, path="/items/search", method="POST",
    ))
    options = RequestOptions(idempotency_key="k", headers={"X-Team": "1"})
    api.walk(api.items.search, {"q": "z"}, options=options)

    first, last = api.transport.calls
    assert first.json() == {"q": "z"}
    assert last.json()  == {"q": "z", "cursor": "b"}
    assert first.headers["Idempotency-Key"] == "k"
    assert last.headers["Idempotency-Key"]  != "k"
    assert last.headers["X-Team"]           == "1"


def test_a_bound_component_keeps_its_values_on_every_page(api):
    api.transport.script(*answer(
        {"next": "b"}, {"next": None}, path="/items/7/parts",
    ))
    parts = api.items.bind(item_id=7).parts
    assert len(api.walk(parts.list)) == 2
    assert api.transport.last.path  == "/items/7/parts"
    assert api.transport.last.query == (("cursor", "b"),)


def test_an_empty_body_ends_the_walk(api):
    api.transport.script(Route("GET", "/items/linked", 200, b""))
    assert api.walk(api.items.linked) == [None]


# ── Following a URL ──────────────────────────────────────────────────────────

@pytest.mark.parametrize("url", [
    "https://api.test/items/linked?page=2",
    "/items/linked?page=2",
    "linked?page=2",
    "?page=2",
])
def test_a_next_url_is_resolved_and_keeps_the_calls_settings(api, url):
    api.transport.script(*answer({"next": url}, {"next": None}))
    options = RequestOptions(timeout=9.0, headers={"X-Team": "1"})
    api.walk(api.items.linked, "b", trace="t", options=options)

    last = api.transport.last
    assert last.url     == "https://api.test/items/linked?page=2"
    assert last.timeout == 9.0
    assert {"authorization", "x-team", "trace"} <= names(last)


@pytest.mark.parametrize("url", [
    "https://evil.test/items/linked", "//evil.test/items/linked",
])
def test_a_next_url_elsewhere_is_sent_no_credentials(api, url):
    api.transport.script(*answer({"next": url}, {"next": None}))
    api.walk(api.items.linked)
    assert api.transport.last.url == "https://evil.test/items/linked"
    assert "authorization" not in names(api.transport.last)


def test_a_url_after_a_post_is_a_plain_get(api):
    api.transport.script(
        *answer({"next": "?page=2"}, path="/items/export", method="POST"),
        *answer({"next": ""}, path="/items/export"),
    )
    assert len(api.walk(api.items.export, {"q": 1})) == 2
    last = api.transport.last
    assert last.method == "GET" and last.content is None
    assert not {"content-type", "idempotency-key"} & names(last)


def test_every_page_raises_the_components_own_error(api):
    api.transport.script(
        *answer({"next": "?page=2"}), Route("GET", "/items/linked", 404),
    )
    seen = []
    with pytest.raises(api.ItemNotFound):
        api.walk(api.items.linked, seen=seen)
    assert len(seen) == 1


# ── Stopping ─────────────────────────────────────────────────────────────────

def test_a_repeated_page_is_refused(api):
    api.transport.script(*answer({"next": "?page=2"}, {"next": "?page=2"}))
    with pytest.raises(PaginationError, match="already visited"):
        api.walk(api.items.linked)


def test_a_repeated_post_is_refused_despite_its_generated_key(api):
    api.transport.script(*answer(
        {"next": "b"}, {"next": "b"}, path="/items/search", method="POST",
    ))
    with pytest.raises(PaginationError, match="already visited"):
        api.walk(api.items.search, {"q": "z"})


def test_a_walk_ends_at_its_page_limit(api):
    api.transport.script(*answer(*[{}] * 4, path="/items/endless"))
    seen = []
    with pytest.raises(PaginationError, match="3 page"):
        api.walk(api.items.endless, seen=seen)
    assert len(seen) == len(api.transport.calls) == 3


# ── The Declared Call ────────────────────────────────────────────────────────

def test_a_mistaken_walk_is_refused_before_it_is_read(api):
    with pytest.raises(DefinitionError, match="next_page"):
        api.items.get.pages(1)
    with pytest.raises(RequestValidationError, match="kind"):
        api.items.counted.pages()
    assert not api.transport.calls


def test_an_operation_is_still_a_function():
    get = awaited.AsyncApi(transport=AsyncMockTransport()).items.get
    assert inspect.iscoroutinefunction(get)
    assert inspect.isfunction(
        blocking.Api(transport=MockTransport()).items.get,
    )
