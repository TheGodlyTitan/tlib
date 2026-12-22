"""Covers walking a listing's items instead of its pages."""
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
    PaginationError,
    RequestValidationError,
    Result,
)
from endpoint.testing import AsyncMockTransport, MockTransport, Route


@dataclass
class Item:
    id: int


@dataclass
class Page[T]:
    data: list[T] | None
    next: int | None = None

    @property
    def items(self) -> list[T] | None:
        return self.data


@dataclass
class Unnamed:
    data: list[Item]
    next: int | None = None


def after(page, sent):
    following = page["next"] if isinstance(page, dict) else page.next
    return None if following is None else {"page": following}


def after_header(page, sent):
    found = page.response.headers.get("x-next")
    return None if found is None else {"page": int(found)}


class Items(Namespace[Item]):
    PATH = "/items"

    @operation("GET", "/", next_page=after)
    def list(self, page: int = 1) -> Page[Item]: ...

    @operation("GET", "/", next_page=after_header)
    def bare(self, page: int = 1) -> Result[list[Item]]: ...

    @operation("GET", "/", next_page=after_header)
    def wrapped(self, page: int = 1) -> Result[Page[Item]]: ...

    @operation(
        "GET", "/", next_page=after,
        response=Page[Item], unwrap=attrgetter("data"),
    )
    def unwrapped(self, page: int = 1) -> list[Item]: ...

    @operation("GET", "/", next_page=after)
    def unnamed(self, page: int = 1) -> Unnamed: ...

    @operation("GET", "/", next_page=after)
    def untyped(self, page: int = 1) -> dict: ...

    @operation("GET", "/")
    def single(self) -> Page[Item]: ...

    @operation(
        "GET", "/", page_limit=2,
        next_page=lambda page, sent: {"page": sent["page"] + 1},
    )
    def endless(self, page: int = 1) -> Page[Item]: ...


class Api(Client):
    HOST = "https://api.test"

    @namespace()
    def items(self) -> Items: ...


class AsyncItems(AsyncNamespace[Item]):
    PATH = "/items"

    @operation("GET", "/", next_page=after)
    async def list(self, page: int = 1) -> Page[Item]: ...

    @operation("GET", "/", next_page=after)
    async def unnamed(self, page: int = 1) -> Unnamed: ...


class AsyncApi(AsyncClient):
    HOST = "https://api.test"

    @namespace()
    def items(self) -> AsyncItems: ...


def body(*ids, following=None):
    return Route.json("GET", "/items", {
        "data": [{"id": number} for number in ids], "next": following,
    })


def linked(*ids, following=None):
    headers = {} if following is None else {"x-next": str(following)}
    found   = [{"id": number} for number in ids]
    return Route.json("GET", "/items", found, headers=headers)


def listing(*answers, name="list"):
    transport = MockTransport()
    transport.script(*answers)
    return getattr(Api(transport=transport).items, name), transport


WANTED = [Item(1), Item(2), Item(3)]


@pytest.mark.parametrize("name", ["list", "unwrapped"])
def test_items_cross_pages_and_empty_ones_do_not_stop_them(name):
    call, transport = listing(
        body(1, 2, following=2), body(following=3), body(3), name=name,
    )
    assert list(call.items()) == WANTED
    assert transport.last.query_map["page"] == ["3"]


def test_a_list_that_kept_its_response_is_read_as_it_is():
    call, _ = listing(linked(1, 2, following=2), linked(3), name="bare")
    assert list(call.items()) == WANTED


def test_a_page_that_kept_its_response_is_opened():
    call, _ = listing(body(1, 2, 3), name="wrapped")
    assert list(call.items()) == WANTED


def test_an_awaited_listing_walks_its_items():
    async def go():
        transport = AsyncMockTransport()
        transport.script(body(1, 2, following=2), body(3))
        items = AsyncApi(transport=transport).items.list.items()
        return [item async for item in items]

    assert asyncio.run(go()) == WANTED


def test_a_page_is_requested_only_when_its_items_are_reached():
    call, transport = listing(body(1, 2, following=2), body(3))
    walk = call.items()
    assert transport.calls == []
    assert [next(walk), next(walk)] == WANTED[:2]
    assert len(transport.calls) == 1
    assert next(walk) == Item(3)


def test_a_null_list_and_an_empty_body_hold_nothing():
    null = Route.json("GET", "/items", {"data": None, "next": None})
    assert list(listing(null)[0].items()) == []
    assert list(listing(Route("GET", "/items", 204))[0].items()) == []


def test_arguments_are_checked_before_the_first_item_is_asked_for():
    call, transport = listing()
    with pytest.raises(RequestValidationError):
        call.items(colour="red")
    assert transport.calls == []


def test_an_operation_without_pages_has_no_items_to_walk():
    with pytest.raises(DefinitionError, match="next_page="):
        listing(name="single")[0].items()


@pytest.mark.parametrize("name, kind", [
    ("unnamed", "Unnamed"), ("untyped", "dict"),
])
def test_a_page_that_does_not_say_where_its_items_are(name, kind):
    call, _ = listing(body(1), name=name)
    with pytest.raises(DefinitionError, match=f"{kind}.*`items`"):
        next(call.items())


def test_an_awaited_page_that_does_not_say_raises_too():
    async def go():
        transport = AsyncMockTransport([body(1)])
        async for _ in AsyncApi(transport=transport).items.unnamed.items():
            pass

    with pytest.raises(DefinitionError, match="Unnamed"):
        asyncio.run(go())


def test_a_later_failure_and_the_page_ceiling_still_raise():
    walk = listing(
        body(1, following=2), Route.json("GET", "/items", {}, 404),
    )[0].items()
    assert next(walk) == Item(1)
    with pytest.raises(NotFoundError):
        next(walk)

    call, _ = listing(body(1), body(2), body(3), name="endless")
    with pytest.raises(PaginationError):
        list(call.items())
