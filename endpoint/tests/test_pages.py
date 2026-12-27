"""Covers the page walk an operation declares, in both execution modes."""
from __future__ import annotations
from collections.abc import AsyncIterator, Collection, Iterator
from pathlib import Path
from types import MappingProxyType, ModuleType, SimpleNamespace
from typing import TYPE_CHECKING, Any, get_type_hints
import asyncio
import inspect
import pydoc

import pytest

from endpoint import (
    RequestValidationError,
    DefinitionError,
    NotFoundError,
    PaginationError,
    RequestOptions,
    AsyncResource,
    AsyncClient,
    BearerAuth,
    operation,
    Resource,
    Client,
    mount,
)
from endpoint.messages import query
from endpoint.testing import AsyncMockTransport, MockTransport, Route
from endpoint.twin import write_twin

from library import BLOCKING, HOST
import listings as awaited

if TYPE_CHECKING:
    from decimal import Decimal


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


def test_an_iterator_in_options_is_sent_with_every_page_and_call(api):
    api.transport.script(*answer(
        {"next": "b"}, {"next": None}, {"next": None},
        path="/items/search", method="POST",
    ))
    options = RequestOptions(params={
        "g": (letter for letter in "ab"),
        "m": {"k": [iter("c")]},
    })
    api.walk(api.items.search, {"q": "z"}, options=options)
    api.walk(api.items.search, {"q": "z"}, options=options)

    sent = (("g", "a"), ("g", "b"), ("m[k][0][0]", "c"))
    assert [call.query for call in api.transport.calls] == [sent] * 3


def test_options_holding_no_iterator_keep_their_mapping():
    params = MappingProxyType({"a": "1", "b": None, "c": {"d": (1,)}})
    assert RequestOptions(params=params).params is params


def test_flat_text_parameters_are_not_searched(monkeypatch):
    seen   = []
    search = query.replace_iterators
    monkeypatch.setattr(
        query, "replace_iterators", lambda value: seen.append(value) or search(value),
    )
    params = {"a": "1", "b": None, "c": "3"}
    assert RequestOptions(params=params).params is params
    assert seen == [params]

    mixed = RequestOptions(params={"a": "1", "b": iter("xy")})
    assert mixed.params == {"a": "1", "b": ["x", "y"]}


def test_an_iterator_added_to_made_options_is_refused(api):
    options = RequestOptions(params={})
    options.params["g"] = iter("ab")
    with pytest.raises(RequestValidationError, match="iterator"):
        api.walk(api.items.linked, options=options)
    assert api.transport.calls == []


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


class OneShot(Collection):
    """A collection, not an iterator, which can be read only once."""

    def __init__(self, *items):
        self.left = iter(items)

    def __iter__(self):
        return self.left

    def __len__(self):
        return 2

    def __contains__(self, item):
        return False


@pytest.mark.parametrize("make", [OneShot, lambda *items: (i for i in items)])
def test_a_query_that_reads_once_is_sent_with_every_page(mode, make):
    def following(page, sent):
        return {"n": sent["n"] + 1} if sent["n"] < 3 else None

    base = Resource if mode is BLOCKING else AsyncResource

    class Things(base):
        if mode is BLOCKING:
            @operation.get("/x", next_page=following)
            def search(self, q: Any, n: int = 1) -> dict[str, Any]: ...
        else:
            @operation.get("/x", next_page=following)
            async def search(self, q: Any, n: int = 1) -> dict[str, Any]: ...

    def c(self): ...

    c.__annotations__ = {"return": Things}
    transport = mode.mock(*[Route.json("GET", "/x", {})] * 3)
    api       = type("Api", (mode.client,), {"HOST": HOST, "c": mount()(c)})(
        transport=transport,
    )

    async def read():
        return [page async for page in api.c.search.pages(make("a", "b"))]

    if mode is BLOCKING:
        list(api.c.search.pages(make("a", "b")))
    else:
        asyncio.run(read())
    assert [call.query for call in transport.calls] == [
        (("q", "a"), ("q", "b"), ("n", str(n))) for n in (1, 2, 3)
    ]


@pytest.mark.parametrize("limit", [0, -1])
def test_a_page_limit_no_walk_can_keep_is_refused_where_declared(limit):
    with pytest.raises(DefinitionError, match=f"list'.*page_limit={limit};"):
        @operation.get("/", next_page=lambda page, sent: None, page_limit=limit)
        def list(self) -> dict: ...


@pytest.mark.parametrize("url", ["", "/items/linked?kind=a", "?kind=a"])
def test_a_first_page_that_leads_back_to_itself_is_read_once(api, url):
    api.transport.script(*answer({"next": url}))
    seen = []
    if not url:
        api.walk(api.items.linked, seen=seen)
    else:
        with pytest.raises(PaginationError, match="already visited"):
            api.walk(api.items.linked, seen=seen)
    assert len(seen) == len(api.transport.calls) == 1


@pytest.mark.parametrize("body, said", [
    ({}, "could not read its next page: KeyError"),
    ({"next": "http://[bad"}, "not a URL"),
    ({"next": 5}, "returning int"),
])
def test_a_next_page_that_cannot_be_read_names_the_operation(api, body, said):
    api.transport.script(*answer(body))
    with pytest.raises(PaginationError, match=said) as caught:
        api.walk(api.items.linked)
    assert "Items.linked" in str(caught.value)
    assert "[bad" not in str(caught.value)


def test_an_endpoint_error_from_a_next_page_is_kept(api):
    api.transport.script(*answer({"error": True}))
    with pytest.raises(NotFoundError, match="no such page"):
        api.walk(api.items.linked)


def test_a_key_the_caller_wrote_as_a_header_stays_with_the_first_page(api):
    api.transport.script(*answer(
        {"next": "b"}, {"next": "c"}, {"next": None},
        path="/items/search", method="POST",
    ))
    options = RequestOptions(headers={"Idempotency-Key": "k"})
    api.walk(api.items.search, {}, options=options)
    keys = [call.headers["Idempotency-Key"] for call in api.transport.calls]
    assert keys[0] == "k"
    assert len(set(keys)) == 3


def test_an_iterator_is_sent_with_every_page(api):
    api.transport.script(*answer([1], [], path="/items"))
    api.walk(api.items.counted, (kind for kind in "ab"))
    kinds = [call.query_map["kind"] for call in api.transport.calls]
    assert kinds == [["a", "b"]] * 2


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


def test_a_bound_call_reports_its_name_and_signature_without_self():
    for client in (
        awaited.AsyncApi(transport=AsyncMockTransport()),
        blocking.Api(transport=MockTransport()),
    ):
        get = client.items.get
        assert get.__name__ == "get"
        assert list(inspect.signature(get).parameters) == ["item_id"]


class Shelf(Resource):
    @operation.get("/")
    def find(self, limit: int = 20) -> list[int]: ...

    @operation.get("/unread")
    def unread(self, price: Decimal): ...


class AsyncShelf(AsyncResource):
    @operation.get("/")
    async def find(self, limit: int = 20) -> list[int]: ...

    @operation.get("/unread")
    async def unread(self, price: Decimal): ...


class ShelfApi(Client):
    HOST = "https://api.test"

    @mount()
    def shelf(self) -> Shelf: ...


class AsyncShelfApi(AsyncClient):
    HOST = "https://api.test"

    @mount()
    def shelf(self) -> AsyncShelf: ...


SHELVES = pytest.mark.parametrize("make, kind", [
    (lambda: ShelfApi(transport=MockTransport()), Iterator),
    (lambda: AsyncShelfApi(transport=AsyncMockTransport()), AsyncIterator),
], ids=["blocking", "awaited"])


@SHELVES
def test_a_walk_reports_the_parameters_of_its_operation(make, kind):
    find   = make().shelf.find
    listed = inspect.signature(find)
    for walk, page in ((find.pages, list[int]), (find.items, Any)):
        assert inspect.signature(walk).parameters == listed.parameters
        assert inspect.signature(walk).return_annotation.__origin__ is kind
        assert get_type_hints(walk) == {"limit": int, "return": kind[page]}


@SHELVES
def test_a_walk_is_described_only_when_asked(make, kind):
    unread = make().shelf.unread
    walked = inspect.signature(unread.pages)
    assert list(walked.parameters) == ["price"]
    assert walked.return_annotation == kind[Any]
    with pytest.raises(NameError, match="Decimal"):
        get_type_hints(unread.pages)


@SHELVES
def test_help_on_a_walk_shows_the_parameters_of_its_operation(make, kind):
    find = make().shelf.find
    for walk, name in ((find.pages, "walk"), (find.items, "walk_items")):
        shown = pydoc.render_doc(walk, renderer=pydoc.plaintext)
        assert f"{name}(limit: " in shown
        assert f"-> collections.abc.{kind.__name__}[" in shown


@SHELVES
def test_a_walk_names_the_method_it_calls(make, kind):
    find = make().shelf.find
    for walk, name in ((find.pages, "walk"), (find.items, "walk_items")):
        assert inspect.isroutine(walk)
        assert walk.__name__ == name
        assert walk.__qualname__.endswith(f"Caller.{name}")
        assert walk.__module__.startswith("endpoint.operations.")
        assert "described" not in walk.__module__


def signed_fetch(self, item_id: int) -> None: ...


signed_fetch.__signature__ = inspect.signature(signed_fetch)


class Signed(Resource):
    get = operation.get("/{item_id}")(signed_fetch)


class AsyncSigned(AsyncResource):
    get = operation.get("/{item_id}")(signed_fetch)


class SignedApi(Client):
    HOST = "https://api.test"

    @mount()
    def signed(self) -> Signed: ...


class AsyncSignedApi(AsyncClient):
    HOST = "https://api.test"

    @mount()
    def signed(self) -> AsyncSigned: ...


def test_a_declaration_with_its_own_signature_is_reported_without_self():
    for client in (
        AsyncSignedApi(transport=AsyncMockTransport()),
        SignedApi(transport=MockTransport()),
    ):
        get = client.signed.get
        assert list(inspect.signature(get).parameters) == ["item_id"]
