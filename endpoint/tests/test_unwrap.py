"""Covers an operation returning what is inside its response envelope."""
from __future__ import annotations
from dataclasses import dataclass
from operator import attrgetter
import asyncio

import pytest

from endpoint import (
    AsyncClient,
    AsyncNamespace,
    Client,
    DefinitionError,
    Namespace,
    namespace,
    NotFoundError,
    operation,
    ResponseValidationError,
    Result,
    Stream,
)
from endpoint.testing import AsyncMockTransport, MockTransport, Route


@dataclass
class Item:
    id: int


@dataclass
class Envelope[T]:
    data: T
    next: int | None = None


@dataclass
class Tagged:
    item: Item
    etag: str | None


class Empty(NotFoundError):
    """The SDK's own reading of an envelope with nothing in it."""


def first(found: Result[Envelope[list[Item]]]) -> Item:
    if not found.value.data:
        raise Empty("nothing there", found.response)
    return found.value.data[0]


def after(page, sent):
    return None if page.next is None else {"page": page.next}


class Records[RecordT](Namespace[RecordT]):
    @operation(
        "GET", "/one",
        response = Envelope[RecordT],
        unwrap   = attrgetter("data"),
    )
    def retrieve(self) -> RecordT: ...

    @operation(
        "GET", "/", next_page=after,
        response = Envelope[list[RecordT]],
        unwrap   = attrgetter("data"),
    )
    def list(self, page: int = 1) -> list[RecordT]: ...


class Items(Records[Item]):
    PATH = "/items"

    @operation(
        "GET", "/one",
        response = Result[Envelope[Item]],
        unwrap   = lambda found: Tagged(
            found.value.data, found.response.headers.get("etag"),
        ),
    )
    def tagged(self) -> Tagged: ...

    @operation("GET", "/", response=Result[Envelope[list[Item]]], unwrap=first)
    def newest(self) -> Item: ...

    @operation(
        "GET", "/",
        response = Envelope[list[Item]],
        unwrap   = lambda found: found.data[0],
    )
    def unguarded(self) -> Item: ...


class Api(Client):
    HOST = "https://api.test"

    @namespace()
    def items(self) -> Items: ...


class AsyncItems(AsyncNamespace[Item]):
    PATH = "/items"

    @operation(
        "GET", "/", next_page=after,
        response = Envelope[list[Item]],
        unwrap   = attrgetter("data"),
    )
    async def list(self, page: int = 1) -> list[Item]: ...


class AsyncApi(AsyncClient):
    HOST = "https://api.test"

    @namespace()
    def items(self) -> AsyncItems: ...


ONE   = Route.json("GET", "/items/one", {"data": {"id": 1}})
PAGES = [
    Route.json("GET", "/items", {"data": [{"id": 1}], "next": 2}),
    Route.json("GET", "/items", {"data": [{"id": 2}]}),
]


def api(*routes):
    return Api(transport=MockTransport(list(routes)))


def test_the_result_is_what_the_function_returns():
    assert api(ONE).items.retrieve() == Item(1)


def test_a_result_reaches_the_function_with_its_response():
    assert api(ONE).items.tagged() == Tagged(Item(1), None)


def test_a_walk_reads_the_envelope_and_yields_its_contents():
    transport = MockTransport()
    transport.script(*PAGES)
    pages = Api(transport=transport).items.list.pages()
    assert list(pages) == [[Item(1)], [Item(2)]]


def test_an_awaited_operation_unwraps_too():
    async def read():
        transport = AsyncMockTransport()
        transport.script(*PAGES)
        listing = AsyncApi(transport=transport).items.list
        return [page async for page in listing.pages()]

    assert asyncio.run(read()) == [[Item(1)], [Item(2)]]


def test_an_empty_body_is_not_opened():
    assert api(Route("GET", "/items/one", 204)).items.retrieve() is None


def test_a_rejected_status_is_not_opened():
    with pytest.raises(NotFoundError):
        api(Route.json("GET", "/items/one", {}, 404)).items.retrieve()


def test_a_function_that_fails_raises_endpoints_error():
    empty = Route.json("GET", "/items", {"data": []})
    with pytest.raises(ResponseValidationError, match="unguarded") as caught:
        api(empty).items.unguarded()
    assert isinstance(caught.value.__cause__, IndexError)


def test_an_error_the_function_raises_itself_is_kept():
    with pytest.raises(Empty):
        api(Route.json("GET", "/items", {"data": []})).items.newest()


@pytest.mark.parametrize("model", [None, Stream])
def test_an_envelope_must_be_named(model):
    with pytest.raises(DefinitionError, match="unwrap="):
        class Bad(Namespace[Item]):
            @operation("GET", "/", response=model, unwrap=attrgetter("data"))
            def retrieve(self) -> Item: ...
