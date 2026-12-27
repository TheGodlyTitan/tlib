"""Covers what every client offers whatever its operations declare."""
from __future__ import annotations
from typing import Annotated, Any
import asyncio

import pytest

from endpoint import (
    RequestValidationError,
    ConfigurationError,
    DefinitionError,
    HTTPXTransport,
    AsyncResource,
    RequestOptions,
    HTTPStatusError,
    ConflictError,
    NotFoundError,
    ClientOptions,
    MemoryCache,
    AsyncClient,
    BearerAuth,
    ApiKeyAuth,
    Resource,
    mount,
    operation,
    Response,
    Client,
    NoAuth,
    Header,
    Query,
    Path,
    Body,
)
from endpoint.testing import Route, check_operations

from library import AWAITED, BLOCKING, HOST, Book


ONE = Route.json("GET", "/books/1", {"id": 1, "title": "Emma"})


# ── Lifetime ─────────────────────────────────────────────────────────────────

class Counting:
    """Stands in for a transport, counting how often it is closed."""

    closed = 0

    def send(self, request):
        return Response(200)

    def close(self):
        self.closed += 1


class AsyncCounting:
    """The awaited twin of `Counting`."""

    closed = 0

    async def send(self, request):
        return Response(200)

    async def close(self):
        self.closed += 1


@pytest.fixture
def counting(mode):
    return Counting() if mode is BLOCKING else AsyncCounting()


def test_closing_twice_closes_the_transport_once(mode, counting):
    library = mode.library(counting)
    assert repr(library) == f"<Library {HOST} open>"
    mode.run(library.close)
    mode.run(library.close)
    assert counting.closed == 1
    assert repr(library) == f"<Library {HOST} closed>"


@pytest.mark.parametrize("operate", [
    lambda library: library.books.get(1),
    lambda library: library.request("GET", "/books/1", dict),
    lambda library: library.follow(f"{HOST}/books/1", dict),
])
def test_a_closed_client_refuses_every_call(mode, counting, operate):
    library = mode.library(counting)
    books   = library.books
    mode.run(library.close)
    with pytest.raises(ConfigurationError, match="is closed"):
        mode.run(lambda: operate(library))
    assert books is not None


def test_leaving_a_with_block_closes_a_client_even_on_an_error():
    transport = Counting()
    with pytest.raises(RuntimeError), BLOCKING.library(transport):
        raise RuntimeError
    assert transport.closed == 1

    awaited = AsyncCounting()

    async def go():
        async with AWAITED.library(awaited):
            raise RuntimeError
    with pytest.raises(RuntimeError):
        asyncio.run(go())
    assert awaited.closed == 1


# ── Configuration ────────────────────────────────────────────────────────────

def test_a_transport_must_match_its_client(mode):
    other = AsyncCounting() if mode is BLOCKING else Counting()
    with pytest.raises(ConfigurationError, match="coroutine function"):
        mode.library(other)
    with pytest.raises(ConfigurationError, match=r"no send\(\) and close"):
        mode.library(object())


def test_a_blocking_client_refuses_an_awaited_cache():
    class Awaited:
        async def get(self, key): ...

    with pytest.raises(ConfigurationError, match="blocking client"):
        BLOCKING.library(BLOCKING.mock(), {"cache": Awaited()})


async def later(*args):
    pass


class AsyncToken(BearerAuth):
    async def refresh(self, response): ...


class AsyncStore:
    async def get(self, key): ...
    async def set(self, key, value): ...


@pytest.mark.parametrize("options", [
    {"auth": AsyncToken("t")}, {"before_send": later}, {"cache": AsyncStore()},
    {"headers": ["X-Version"]},
])
def test_a_refused_setting_leaves_no_transport_open(monkeypatch, options):
    made = []
    monkeypatch.setattr(
        "endpoint.clients.client.HTTPXTransport", lambda: made.append(1),
    )
    with pytest.raises((ConfigurationError, AttributeError)):
        Client(HOST, **options)
    assert not made


def test_an_awaited_client_accepts_a_blocking_cache():
    cache   = MemoryCache()
    first   = Route.json("GET", "/books/1", {"id": 1}, headers={"ETag": "a"})
    library = AWAITED.library(AWAITED.mock(first), {"cache": cache})
    AWAITED.run(lambda: library.books.get(1))
    assert len(cache) == 1


def test_a_client_makes_its_own_transport_and_closes_it():
    with BLOCKING.client() as library:
        transport = library.transport
        assert isinstance(transport, HTTPXTransport)
    assert transport.client.is_closed


@pytest.mark.parametrize("options", [
    {"key": ""}, {"key": "a", "location": "cookie"},
])
def test_an_api_key_that_cannot_be_sent_is_refused(options):
    with pytest.raises(ConfigurationError):
        ApiKeyAuth(**options)


@pytest.mark.parametrize("host", [
    "https://a.test:abc", "https://a.test:99999", "https://a .test",
    "https://a.test ", "https://a.test\n", "https://a.test/v1 ",
    "https://a.test/v\t1", "https://u:SEC/RET@a.test",
    "https://user:/SEC@h.test", "https://user:12/SEC@h.test",
    "https://u:p@ss/SEC@h.test", "user:SEC/x@h.test", "user:SEC//x@h.test",
    "https:///SEC/x@h.test", "https://user:/SEC?x@h.test",
])
def test_a_host_that_cannot_be_reached_is_refused(mode, host):
    with pytest.raises(ConfigurationError, match="not a URL") as error:
        mode.library(mode.mock(), {"host": host})
    assert "SEC" not in str(error.value)


@pytest.mark.parametrize("host", [
    "https://a.test:", "https://a b:pw@a.test", "https://a.test/a b",
    "https://a.test/\u00a0x", "https://\u200c.test",
    "https://a.test/pkg@1.2", "https://a.test:80/%40me",
])
def test_a_host_that_can_be_sent_stays_accepted(mode, host):
    mode.library(mode.mock(), {"host": host})


def test_a_hosts_trailing_slash_is_dropped():
    assert BLOCKING.library(BLOCKING.mock(), {"host": f"{HOST}/"}).host == HOST


@pytest.mark.parametrize("name", ["decode", "encode"])
def test_half_an_adapter_is_refused(name):
    half = type("Half", (), {name: lambda self, *args: None})()
    with pytest.raises(ConfigurationError, match="not an adapter"):
        BLOCKING.library(BLOCKING.mock(), {"adapter": half})


def test_no_auth_sends_nothing(mode):
    transport = mode.mock(ONE)
    library   = mode.library(transport, {"auth": NoAuth()})
    mode.run(lambda: library.books.get(1))
    assert transport.last.headers == {}


def test_the_options_type_carries_a_subclass_constructor(mode):
    options: ClientOptions = {"timeout": 2.5, "params": {"v": "2"}}
    transport = mode.mock(ONE)
    library   = mode.library(transport, options)
    mode.run(lambda: library.books.get(1))
    assert transport.last.timeout == 2.5
    assert transport.last.query == (("v", "2"),)


# ── Undeclared calls ─────────────────────────────────────────────────────────

def test_a_followed_link_is_sent_as_given(mode):
    transport = mode.mock(ONE)
    library   = mode.library(transport, {
        "auth": BearerAuth("t"), "params": {"added": "no"},
    })
    url  = f"{HOST}/books/1?b=2&a=1"
    book = mode.run(lambda: library.follow(url, Book))
    assert book == Book(1, "Emma")
    assert transport.last.query == (("b", "2"), ("a", "1"))
    assert transport.last.headers["Authorization"] == "Bearer t"


def test_a_followed_link_to_another_origin_is_unsigned(mode):
    transport = mode.mock(ONE)
    library   = mode.library(transport, {
        "auth": BearerAuth("t"), "headers": {"Cookie": "a=b", "X-Kept": "1"},
    })
    mode.run(lambda: library.follow("https://cdn.test/books/1", Book))
    assert transport.last.headers == {"X-Kept": "1"}


class Unfiled(NotFoundError):
    """Raised by one client's `ERRORS` alone."""


@pytest.mark.parametrize("call", [
    lambda library: library.request("GET", "/x", dict),
    lambda library: library.follow(f"{HOST}/x", dict),
])
def test_an_undeclared_call_reads_the_clients_error_map(mode, call):
    library = mode.library(
        mode.mock(Route("GET", "/x", 404)), ERRORS={404: Unfiled},
    )
    with pytest.raises(Unfiled):
        mode.run(lambda: call(library))


def test_a_followed_link_that_fails_raises_its_status(mode):
    library = mode.library(mode.mock(Route("GET", "/books/1", 404, b'{"a": 1}')))
    with pytest.raises(NotFoundError) as caught:
        mode.run(lambda: library.follow(f"{HOST}/books/1", Book))
    assert (caught.value.body, caught.value.detail) == ({"a": 1}, None)


# ── Declarations ─────────────────────────────────────────────────────────────

class Shelves(Resource[dict]):
    PATH = "/rooms/{room}/shelves"

    @operation.get("/{shelf}")
    def get(
        self,
        shelf:   Annotated[int, Path(encoder=lambda number: f"s{number}")],
        size:    Annotated[int | None, Query] = None,
        options: RequestOptions | None        = None,
    ) -> dict[str, Any]: ...

    @operation.get("/")
    def list(
        self, trace: Annotated[str | None, Header("X-Trace")] = None,
    ) -> dict[str, Any]: ...


class Building(Client):
    HOST = HOST

    @mount()
    def shelves(self) -> Shelves: ...


@pytest.fixture
def building():
    transport = BLOCKING.mock(
        Route.json("GET", "/rooms/a/shelves/s2", {}),
        Route.json("GET", "/rooms/a/shelves", {}),
    )
    return Building(transport=transport)


def test_a_marker_may_be_a_class_or_carry_an_encoder(building):
    building.shelves.bind(room="a").get(2, size=3)
    assert building.transport.last.path == "/rooms/a/shelves/s2"
    assert building.transport.last.query == (("size", "3"),)


def test_a_header_argument_is_sent_only_when_given(building):
    building.shelves.bind(room="a").list(trace="t-1")
    assert building.transport.last.headers == {"X-Trace": "t-1"}


def test_an_omitted_header_is_not_sent(building):
    shelves = building.shelves.bind(room="a")
    shelves.list()
    assert building.transport.last.headers == {}


def test_a_name_no_path_declares_cannot_be_bound(building):
    with pytest.raises(DefinitionError, match="no path parameter.* floor"):
        building.shelves.bind(floor=1)


def test_a_call_without_a_path_value_names_it(building):
    with pytest.raises(RequestValidationError, match="missing a value for room"):
        building.shelves.get(2)
    assert not building.shelves.is_ready
    assert building.shelves.bind(room="a").is_ready
    assert building.transport.calls == []


def test_options_of_another_type_are_refused(building):
    with pytest.raises(RequestValidationError, match="must be a RequestOptions"):
        building.shelves.bind(room="a").get(2, options={"timeout": 1})


class Demanding(Resource[dict]):
    @operation.get("/")
    def get(self, options: RequestOptions) -> dict[str, Any]: ...


class Demands(Client):
    HOST = HOST

    @mount()
    def demanding(self) -> Demanding: ...


def test_options_a_caller_must_pass_are_a_definition_error():
    with pytest.raises(DefinitionError, match="'options'"):
        check_operations(Demands(transport=BLOCKING.mock()))


class Forms(Resource[dict]):
    @operation.post("/")
    def send(
        self,
        body: Annotated[Any, "a note", Body(media_type="multipart/form-data")],
    ) -> dict[str, Any]: ...


class Office(Client):
    HOST = HOST

    @mount()
    def forms(self) -> Forms: ...


def test_a_multipart_scalar_is_a_field_and_the_rest_are_files():
    transport = BLOCKING.mock(Route.json("POST", "/", {}))
    Office(transport=transport).forms.send({"copies": 2, "scan": b"raw"})
    assert transport.last.files == (("copies", (None, "2")), ("scan", b"raw"))


def test_mounts_and_operations_name_themselves(building):
    assert repr(Building.shelves).startswith("<Mount shelves")
    assert repr(Shelves.get) == "<Operation GET /{shelf}>"


def test_a_mount_read_from_anything_else_is_refused():
    with pytest.raises(DefinitionError):
        Building.shelves.__get__(object(), object)


class AsyncExports(AsyncResource[dict]):
    @operation.get("/csv", media_type="text/csv")
    async def rows(self) -> dict[str, Any]: ...


class AsyncReports(AsyncClient):
    HOST = HOST

    @mount()
    def exports(self) -> AsyncExports: ...


def test_a_whole_body_of_another_type_is_refused_when_awaited():
    transport = AWAITED.mock(Route.json("GET", "/csv", {}))
    reports   = AsyncReports(transport=transport)
    with pytest.raises(Exception, match="declared to return text/csv"):
        AWAITED.run(lambda: reports.exports.rows())


def test_a_status_outside_the_success_range_raises_for_an_undeclared_call(mode):
    library = mode.library(mode.mock(
        Route("GET", "/x", 299), Route("GET", "/x", 199), Route("GET", "/x", 304),
    ))
    assert mode.run(lambda: library.request("GET", "/x", bytes)) == b""
    for _ in range(2):
        with pytest.raises(HTTPStatusError):
            mode.run(lambda: library.request("GET", "/x", bytes))


def test_a_query_value_named_in_a_call_replaces_the_default(mode):
    transport = mode.mock(ONE)
    library   = mode.library(transport, {"params": {"page": "1", "lang": "en"}})
    mode.run(lambda: library.request("GET", "/books/1", Book, params={"page": 2}))
    assert transport.last.query == (("lang", "en"), ("page", "2"))


class Status(Resource[dict]):
    AUTH = False


class AsyncStatus(AsyncResource[dict]):
    AUTH = False


class Monitored(Client):
    HOST = HOST

    @mount()
    def status(self) -> Status: ...


class AsyncMonitored(AsyncClient):
    HOST = HOST

    @mount()
    def status(self) -> AsyncStatus: ...


@pytest.mark.parametrize("client, mode", [
    (Monitored, BLOCKING), (AsyncMonitored, AWAITED),
])
def test_an_unsigned_components_own_request_carries_no_credential(client, mode):
    transport = mode.mock(ONE)
    api       = client(transport=transport, auth=BearerAuth("s3cr3t"))
    mode.run(lambda: api.status.request("GET", "/books/1", Book))
    assert transport.last.headers == {}


@pytest.mark.parametrize("name", ["timeout", "deadline"])
@pytest.mark.parametrize("per_call", [True, False], ids=["call", "client"])
def test_a_limit_no_float_holds_is_no_limit(mode, name, per_call):
    transport = mode.mock(ONE)
    limits    = {name: 10**400}
    settings  = {} if per_call else limits
    given     = {"options": RequestOptions(**limits)} if per_call else {}
    library   = mode.client(host=HOST, transport=transport, **settings)
    mode.run(lambda: library.request("GET", "/books/1", dict, **given))
    held = transport.last.timeout
    # The transport writes an infinite one as no limit.
    assert held == float("inf")


def test_a_client_undoes_an_inherited_error_with_none(mode):
    class Base(mode.client):
        HOST   = "https://h.test"
        ERRORS = {404: ConflictError, 409: ConflictError}

    class Sub(Base):
        ERRORS = {404: None}

    def ask(kind):
        api = kind(transport=mode.mock(Route("GET", "/x", 404)))
        mode.run(lambda: api.request("GET", "/x", dict))

    with pytest.raises(ConflictError):
        ask(Base)
    with pytest.raises(NotFoundError):
        ask(Sub)


@pytest.mark.parametrize("rule", [1, "NotFoundError"])
def test_an_error_rule_that_is_neither_none_nor_callable_is_refused(mode, rule):
    kind = type("Api", (mode.client,), {"ERRORS": {404: rule}})
    with pytest.raises(ConfigurationError, match="neither an exception class"):
        kind("https://h.test", transport=mode.mock())


def test_a_codec_of_none_leaves_the_body_to_the_adapter(mode):
    class Upper:
        """An adapter that reads CSV itself."""

        def decode(self, content, target):
            return content.decode().upper()

        convert = encode = decode

    class Plain(mode.client):
        HOST   = "https://h.test"
        CODECS = {"text/csv": None}

    csv = Route("GET", "/x", 200, b"a\n1\n", {"content-type": "text/csv"})
    api = Plain(transport=mode.mock(csv), adapter=Upper())
    assert mode.run(lambda: api.request("GET", "/x", dict)) == "A\n1\n"


def test_a_client_that_was_not_set_up_can_be_shown(mode):
    seen = []

    class Api(mode.client):
        def __init__(self, **settings):
            try:
                super().__init__(**settings)
            finally:
                seen.append(repr(self))

    with pytest.raises(ConfigurationError):
        Api(host="https://h.test", timeout=-1)
    seen.append(repr(Api.__new__(Api)))
    assert seen == ["<Api not set up>"] * 2
