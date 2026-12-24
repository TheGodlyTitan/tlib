"""Covers listing a client's operations, and the ones nothing called."""
from __future__ import annotations
from enum import Enum, StrEnum
import asyncio

import pytest

from endpoint import (
    AsyncClient,
    AsyncResource,
    AsyncStream,
    Client,
    DefinitionError,
    Format,
    Resource,
    mount,
    NotFoundError,
    operation,
    RequestValidationError,
)
from endpoint.testing import (
    AsyncMockTransport,
    check_operations,
    list_operations,
    MockTransport,
    OperationInfo,
    Route,
    uncalled_operations,
)


class Replies(Resource[dict]):
    PATH = "/{comment_id}/replies"

    @operation("GET", "/")
    def list(self) -> dict: ...

    @mount()
    def nested(self) -> Replies: ...


class Records(Resource[dict]):
    @operation("GET", "/")
    def list(self) -> dict: ...

    @operation("GET", "/{key}")
    def retrieve(self, key: str) -> dict: ...


class Members(Records):
    PATH = "/members"

    @operation("GET", "/{state}")
    def by_state(self, state: str) -> dict: ...

    @mount()
    def replies(self) -> Replies: ...


class Quiet(Records):
    """Takes away one operation its base has."""

    PATH = "/quiet"
    list = None


class Api(Client):
    HOST = "https://api.test"

    @mount()
    def members(self) -> Members: ...

    @mount(path="/{year}/members", year=2026)
    def past(self) -> Records: ...

    @mount()
    def quiet(self) -> Quiet: ...


class AsyncThings(AsyncResource[dict]):
    PATH = "/things"

    @operation("GET", "/")
    async def list(self) -> dict: ...

    @operation("DELETE", "/{key}")
    async def delete(self, key: str) -> None: ...


class AsyncApi(AsyncClient):
    HOST = "https://api.test"

    @mount()
    def things(self) -> AsyncThings: ...


EVERY = [
    OperationInfo("members.list", "GET", "/members"),
    OperationInfo("members.retrieve", "GET", "/members/{key}"),
    OperationInfo("members.by_state", "GET", "/members/{state}"),
    OperationInfo(
        "members.replies.list", "GET", "/members/{comment_id}/replies",
    ),
    OperationInfo("past.list", "GET", "/{year}/members"),
    OperationInfo("past.retrieve", "GET", "/{year}/members/{key}"),
    OperationInfo("quiet.retrieve", "GET", "/quiet/{key}"),
]


def build(*routes):
    return Api(transport=MockTransport(list(routes)))


def names(operations):
    return [operation.name for operation in operations]


def test_every_operation_is_listed_by_its_attribute_path():
    assert list_operations(build()) == EVERY


def test_a_class_is_listed_without_building_a_client():
    assert list_operations(Api) == EVERY
    assert names(list_operations(AsyncApi)) == ["things.list", "things.delete"]


def test_a_new_client_has_called_nothing():
    assert uncalled_operations(build()) == EVERY


def test_two_operations_with_one_path_shape_are_told_apart():
    api = build(Route.json("GET", "/members/LA", {}))
    api.members.by_state("LA")
    left = names(uncalled_operations(api))
    assert "members.by_state" not in left
    assert "members.retrieve" in left


def test_one_declaration_counts_once_for_each_mount():
    api = build(Route.json("GET", "/2026/members", {}))
    api.past.list()
    left = names(uncalled_operations(api))
    assert "past.list" not in left
    assert "members.list" in left


def test_a_bound_component_and_a_walk_count():
    api = build(Route.json("GET", "/members/9/replies", {}))
    api.members.replies.bind(comment_id=9).list()
    assert "members.replies.list" not in names(uncalled_operations(api))


def test_a_rejected_call_counts():
    api = build(Route.json("GET", "/members/x", {}, 404))
    with pytest.raises(NotFoundError):
        api.members.retrieve("x")
    assert "members.retrieve" not in names(uncalled_operations(api))


def test_a_call_refused_before_it_was_built_does_not_count():
    api = build()
    with pytest.raises(RequestValidationError):
        api.members.replies.list()
    with pytest.raises(RequestValidationError):
        api.members.retrieve()
    left = names(uncalled_operations(api))
    assert "members.replies.list" in left
    assert "members.retrieve"     in left


def test_several_clients_count_together():
    first  = build(Route.json("GET", "/members", {}))
    second = build(Route.json("GET", "/quiet/x", {}))
    first.members.list()
    second.quiet.retrieve("x")
    left = names(uncalled_operations(first, second))
    assert len(left) == len(EVERY) - 2


def test_an_awaited_client_and_a_closed_one_are_read():
    transport = AsyncMockTransport([Route.json("GET", "/things", {})])

    async def go():
        async with AsyncApi(transport=transport) as api:
            await api.things.list()
        return api

    assert names(uncalled_operations(asyncio.run(go()))) == ["things.delete"]


# ── Broken Declarations ──────────────────────────────────────────────────────

class Unanswered(Resource):
    PATH = "/unanswered"

    @operation("GET", "/")
    def fine(self) -> dict: ...

    @operation("GET", "/x")
    def silent(self): ...


class Reports(Resource):
    PATH = "/reports"

    @operation("GET", "/", formats=(Format("text/csv", AsyncStream),))
    def read(self) -> dict: ...


class Deep(Resource):
    PATH = "/deep"

    @operation("GET", "/")
    def silent(self): ...

    @mount()
    def again(self) -> Deep: ...


class Holder(Resource):
    PATH = "/holder"

    @mount()
    def deep(self) -> Deep: ...


def mounting(component, **statics):
    class Mounting(Client):
        HOST = "https://api.test"

        @mount(**statics)
        def child(self): ...

    Mounting.child.fn.__annotations__["return"] = component
    return Mounting(transport=MockTransport([]))


def test_sound_clients_pass_and_nothing_counts_as_called():
    api = build()
    check_operations(api)
    check_operations(AsyncApi(transport=AsyncMockTransport([])))
    assert uncalled_operations(api) == EVERY


@pytest.mark.parametrize("component, statics, names", [
    (Unanswered, {},              "Unanswered.silent"),
    (Holder,     {},              "Deep.silent"),
    (Reports,    {},              "Reports.read"),
    (Records,    {"missing": 1},  "missing"),
])
def test_a_broken_declaration_is_found_without_a_call(
    component, statics, names,
):
    api = mounting(component, **statics)
    with pytest.raises(DefinitionError, match=names):
        check_operations(api)
    assert api.transport.calls == []


class Yearly(Resource[dict]):
    @operation("GET", "/")
    def list(self) -> dict: ...


class Years(Client):
    HOST = "https://a.test"

    @mount(path="/{year}/members", year=2025)
    def y2025(self) -> Yearly: ...

    @mount(path="/{year}/members", year=2026)
    def y2026(self) -> Yearly: ...


def test_mounts_differing_in_a_fixed_value_count_apart():
    api = Years(transport=MockTransport([
        Route.json("GET", "/2025/members", {}),
    ]))
    api.y2025.list()
    assert [each.name for each in uncalled_operations(api)] == ["y2026.list"]


class Year(Enum):
    LAST = 2025


class YearText(StrEnum):
    LAST = "2025"


class Parent(Resource[dict]):
    @mount(path="/members")
    def members(self) -> Yearly: ...


class AsyncYearly(AsyncResource[dict]):
    @operation("GET", "/")
    async def list(self) -> dict: ...


class AsyncParent(AsyncResource[dict]):
    @mount(path="/members")
    def members(self) -> AsyncYearly: ...


class Rebound(Client):
    HOST = "https://a.test"

    @mount(path="/{year}", year=2025)
    def past(self) -> Parent: ...


class AsyncRebound(AsyncClient):
    HOST = "https://a.test"

    @mount(path="/{year}", year=2025)
    def past(self) -> AsyncParent: ...


@pytest.mark.parametrize("year", ["2025", Year.LAST, YearText.LAST])
def test_binding_a_fixed_value_again_counts_the_same_mount(year):
    routes = [Route.json("GET", "/2025/members", {})]
    api    = Rebound(transport=MockTransport(routes))
    api.past.bind(year=year).members.list()
    assert uncalled_operations(api) == []

    awaited = AsyncRebound(transport=AsyncMockTransport(routes))
    asyncio.run(awaited.past.bind(year=year).members.list())
    assert uncalled_operations(awaited) == []


def test_a_listing_names_each_method_and_goes_in_a_set():
    assert {each.method for each in set(list_operations(AsyncApi))} == {
        "GET", "DELETE",
    }
