"""Covers what a declaration resolves to: binding, scope and encoding."""
from __future__ import annotations
from typing import Annotated, Any
from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum
from functools import partial, partialmethod, update_wrapper, wraps
import re

import pytest

from endpoint import (
    RequestValidationError,
    AuthenticationError,
    PaginationError,
    DefinitionError,
    ForbiddenError,
    HTTPStatusError,
    RateLimitError,
    AsyncResource,
    StdlibAdapter,
    CSVCodec,
    XMLCodec,
    NotFoundError,
    BearerAuth,
    QueryStyle,
    Resource,
    mount,
    operation,
    RateLimit,
    HTTPMethod,
    paginate,
    Response,
    Client,
    Header,
    Query,
)
from endpoint.testing import MockTransport, Route

from library import BLOCKING, serve


class Color(Enum):
    RED = "red"


@dataclass
class Filters:
    since: date | None = None
    tags:  list[str]   = field(default_factory=list)
    size:  int | None  = field(default=None, metadata={"alias": "pageSize"})


class Leaf(Resource[dict]):
    PATH = "/leaf"

    @operation(HTTPMethod.GET, "/")
    def get(self) -> dict[str, Any]: ...


class Item(Resource[dict]):
    PATH = "/{group}/{kind}/{number}"

    @mount()
    def leaf(self) -> Leaf: ...

    @operation(HTTPMethod.GET, "/")
    def get(self, group: int, kind: str, number: int) -> dict[str, Any]: ...


class Items(Resource[dict]):
    PATH = "/items"

    @mount()
    def item(self) -> Item: ...

    @mount(path="/{group}/{kind}/{number}/leaf")
    def leaf(self) -> Leaf: ...

    @operation(HTTPMethod.GET, "/")
    def search(
        self,
        filters: Annotated[Filters | None, Query(
            spread=True, style=QueryStyle.COMMA,
        )] = None,
        color:   Color | None = None,
        at:      datetime | None = None,
        ratio:   Annotated[float | None, Query(
            encoder=lambda value: f"{value:.2f}",
        )] = None,
        format:  str | None = None,
        accept:  Annotated[str | None, Header()] = None,
        range:   Any = None,
    ) -> dict[str, Any]: ...


class FixedItems(Resource[dict]):
    @operation(HTTPMethod.GET, "/{number}")
    def get(self, number: int) -> dict[str, Any]: ...

    @operation(HTTPMethod.GET, "/{number}/named")
    def named(self, number: int, kind: str = "zz") -> dict[str, Any]: ...


class Api(Client):
    HOST         = "https://api.test"
    ADAPTER      = StdlibAdapter
    QUERY_PARAMS = {"format": "json"}

    @mount()
    def items(self) -> Items: ...

    @mount(path="/items/{group}/{kind}", group=1, kind="x")
    def ones(self) -> FixedItems: ...

    @mount(path="/items/{group}/{kind}", group=2, kind="y")
    def twos(self) -> FixedItems: ...


@pytest.fixture
def transport():
    return MockTransport(fallback=lambda request: Response(
        200, {"content-type": "application/json"}, b"{}", request,
    ))


@pytest.fixture
def api(transport):
    return Api(transport=transport)


# ── Binding ──────────────────────────────────────────────────────────────────

def test_a_bound_value_satisfies_a_declared_argument(api, transport):
    api.items.item.bind(group=1, kind="x", number=3).get()
    assert transport.last.path == "/items/1/x/3"


def test_a_call_overrides_what_was_bound(api, transport):
    api.items.item.bind(group=1, kind="x", number=3).get(number=9)
    assert transport.last.path == "/items/1/x/9"


def test_binding_reaches_parameters_a_child_declares(api, transport):
    bound = api.items.bind(group=1, kind="x", number=3)
    bound.leaf.get()
    bound.item.leaf.get()
    bound.item.get()
    assert transport.paths() == [
        "/items/1/x/3/leaf", "/items/1/x/3/leaf", "/items/1/x/3",
    ]


def test_binding_can_happen_in_stages(api, transport):
    api.items.bind(group=1).item.bind(kind="x").get(number=3)
    assert transport.last.path == "/items/1/x/3"


def test_two_mounts_of_one_component_stay_apart(api, transport):
    api.ones.get(5)
    api.twos.get(5)
    assert transport.paths() == ["/items/1/x/5", "/items/2/y/5"]


def test_a_static_binding_cannot_be_rebound(api, transport):
    api.ones.bind(group=1)
    with pytest.raises(DefinitionError, match="fixed to 1"):
        api.ones.bind(group=2)
    with pytest.raises(RequestValidationError, match="fixed to 'x'"):
        api.ones.named(5, kind="y")
    assert transport.calls == []


def test_an_imperative_call_respects_what_a_mount_fixed(api, transport):
    with pytest.raises(RequestValidationError, match="fixed to 1"):
        api.ones.request("GET", "/5", dict, path_params={"group": 2})
    assert transport.calls == []


def test_a_bound_value_beats_a_declared_default(api, transport):
    api.ones.named(5)
    assert transport.last.path == "/items/1/x/5/named"


def test_a_static_naming_nothing_is_rejected():
    class Typo(Client):
        HOST = "https://api.test"

        @mount(path="/{group}", gruop=1)
        def items(self) -> FixedItems: ...

    with pytest.raises(DefinitionError, match="gruop"):
        Typo(transport=MockTransport()).items


NOTHING = object()


def shelved(mode, above, fixed):
    """Return a component bound to `above`, whose `leaf` mount fixes `fixed`.

    Its classes are made here, so that one test covers both modes.
    """
    def leaf(self): ...
    def shelf(self): ...

    base = Resource if mode is BLOCKING else AsyncResource

    leaf.__annotations__ = {"return": type("Leaf", (base,), {})}

    under = {"leaf": mount("/leaf", shelf=fixed)(leaf)}

    shelf.__annotations__ = {"return": type("Shelf", (base,), under)}

    api = mode.library(mode.mock(), shelf=mount("/{shelf}")(shelf))
    return api.shelf.bind(shelf=above)


@pytest.mark.parametrize("above, fixed", [
    *(("a", value) for value in ("b", None, "", "..", NOTHING, {1})),
    *((value, "a") for value in (None, "", "..", NOTHING, {1})),
    (None, ""),
    ({1}, frozenset({1})),
])
def test_a_mount_fixing_another_value_names_itself(mode, above, fixed):
    expected = f"@mount 'leaf' fixes shelf to {fixed!r}, but {above!r} is"
    with pytest.raises(DefinitionError, match=re.escape(expected)):
        shelved(mode, above, fixed).leaf


@pytest.mark.parametrize("above, fixed", [
    ("1", 1), (None, None), ("", ""), ("..", ".."), (NOTHING, NOTHING),
    ({1}, {1}),
])
def test_a_mount_may_fix_the_value_already_bound(mode, above, fixed):
    assert shelved(mode, above, fixed).leaf.bound == {"shelf": fixed}


def read_leaf(self) -> Leaf: ...
class Caller:
    def __call__(self, component) -> Leaf: ...


@pytest.mark.parametrize("decorator, kind", [
    (operation.get("/x"), "an operation"),
    (operation("POST", "/x"), "an operation"),
    (mount("/x"), "a mount"),
])
@pytest.mark.parametrize("given", [
    partial(read_leaf), partialmethod(read_leaf), Caller(), None,
], ids=lambda given: type(given).__name__)
def test_what_is_not_a_function_cannot_be_declared(decorator, kind, given):
    expected = f"{kind} is declared on a function, not a.*{type(given).__name__}"
    with pytest.raises(DefinitionError, match=expected):
        decorator(given)


@pytest.mark.parametrize("given", [
    classmethod(read_leaf), operation.get("/y")(read_leaf),
], ids=lambda given: type(given).__name__)
def test_an_operation_on_what_cannot_be_called_is_refused(given):
    with pytest.raises(DefinitionError, match="declared on a function"):
        operation.get("/x")(given)


@wraps(read_leaf)
def wrapping(*args): ...


@pytest.mark.parametrize("given", [
    wrapping,
    staticmethod(read_leaf),
    update_wrapper(partial(read_leaf), read_leaf),
    update_wrapper(Caller(), read_leaf),
], ids=lambda given: type(given).__name__)
def test_what_wraps_a_function_can_be_declared(given):
    class Holder(Resource[Any]):
        PATH = "/h"
        get  = operation("GET", "/leaf", response=dict)(given)
        leaf = mount()(given)

    def held(self): ...

    held.__annotations__ = {"return": Holder}

    class Own(Client):
        HOST = "https://api.test"
        kept = mount()(held)

    found = Route.json("GET", "/h/leaf", {"id": 1})
    api   = Own(transport=MockTransport([found]))
    assert api.kept.get() == {"id": 1}
    assert isinstance(api.kept.leaf, Leaf)


class Tree(Resource[dict]):
    PATH = "/{node}"

    @mount(path="/sub")
    def again(self) -> Tree: ...


class Root(Resource[dict]):
    @mount()
    def tree(self) -> Tree: ...


class Forest(Client):
    HOST = "https://api.test"

    @mount(path="/trees")
    def trees(self) -> Root: ...


def test_a_component_mounting_itself_still_binds(transport):
    assert Forest(transport=transport).trees.bind(node=1).bound == {"node": 1}


# ── Query Encoding ───────────────────────────────────────────────────────────

def test_a_model_spreads_into_query_parameters(api, transport):
    filters = Filters(since=date(2026, 1, 2), tags=["a", "b"], size=5)
    api.items.search(filters)
    assert transport.last.query_map == {
        "format": ["json"], "since": ["2026-01-02"],
        "tags": ["a,b"], "pageSize": ["5"],
    }


def test_spreading_a_scalar_is_refused(api):
    with pytest.raises(RequestValidationError, match="spreads"):
        api.items.search(7)


def test_scalars_render_in_their_wire_form(api, transport):
    api.items.search(
        color = Color.RED,
        at    = datetime(2026, 1, 2, 3, 4),
        ratio = 0.5,
        range = {"gte": 1, "lt": {"x": [2]}},
    )
    assert transport.last.query_map == {
        "format": ["json"], "color": ["red"], "at": ["2026-01-02T03:04:00"],
        "ratio": ["0.50"], "range[gte]": ["1"], "range[lt][x][0]": ["2"],
    }


def test_an_argument_replaces_the_client_default(api, transport):
    api.items.search(format="xml")
    assert transport.last.query_map["format"] == ["xml"]


def test_header_names_merge_without_regard_to_case(transport):
    api = Api(transport=transport, headers={"Accept": "a/b"})
    api.items.search(accept="c/d")
    assert transport.last.headers == {"accept": "c/d"}


def test_a_class_header_is_replaced_in_any_case(transport):
    class Labelled(Api):
        HEADERS = {"User-Agent": "sdk/1", "X-Kept": "yes"}

    api = Labelled(transport=transport, headers={"user-agent": "app/2"})
    api.items.search()
    assert transport.last.headers == {"user-agent": "app/2", "X-Kept": "yes"}


def test_a_subclass_adds_to_what_its_parent_declares(transport):
    """The four maps follow one rule, and the nearest class wins."""
    class Base(Api):
        HEADERS      = {"User-Agent": "sdk/1", "X-Kept": "yes"}
        QUERY_PARAMS = {"locale": "en", "units": "si"}
        CODECS       = {"text/base": CSVCodec(), "text/both": CSVCodec()}
        ERRORS       = {404: ParentMissing, 403: AuthenticationError}

    class Middle(Base):
        HEADERS = {"user-agent": "sdk/2"}

    own = XMLCodec()

    class Extended(Middle):
        HEADERS      = {"User-Agent": "sdk/3"}
        QUERY_PARAMS = {"units": "us"}
        CODECS       = {"text/both": own}
        ERRORS       = {404: ClientMissing}

    api = Extended(transport=transport)
    api.items.search()
    assert transport.last.headers == {"User-Agent": "sdk/3", "X-Kept": "yes"}
    assert transport.last.query_map["format"] == ["json"]
    assert transport.last.query_map["locale"] == ["en"]
    assert transport.last.query_map["units"]  == ["us"]
    assert api.runtime.codecs["text/base"] is Base.CODECS["text/base"]
    assert api.runtime.codecs["text/both"] is own
    assert api.runtime.errors == {404: ClientMissing, 403: AuthenticationError}


def test_one_mapping_naming_a_header_twice_sends_the_last(transport):
    twice = {"User-Agent": "sdk/1", "user-agent": "app/2"}
    Api(transport=transport, headers=twice).items.search()
    assert transport.last.headers == {"user-agent": "app/2"}


# ── Scope ────────────────────────────────────────────────────────────────────

class ParentMissing(NotFoundError): ...
class ClientMissing(NotFoundError): ...


class Child(Resource[dict]):
    PATH = "/child"

    @operation(HTTPMethod.GET, "/")
    def get(self) -> dict[str, Any]: ...


class Parent(Resource[dict]):
    PATH   = "/parent"
    AUTH   = False
    HOST   = "https://files.test/"
    ERRORS = {404: ParentMissing}

    @mount()
    def child(self) -> Child: ...


class Scoped(Client):
    HOST = "https://api.test"

    @mount()
    def parent(self) -> Parent: ...


def missing(path):
    return Route.json("GET", path, {}, 404)


def test_a_child_inherits_errors_auth_and_host():
    transport = MockTransport([missing("/parent/child")])
    api       = Scoped(transport=transport, auth=BearerAuth("secret"))
    with pytest.raises(ParentMissing):
        api.parent.child.get()
    assert transport.last.url == "https://files.test/parent/child"
    assert "Authorization" not in transport.last.headers

    with pytest.raises(ParentMissing):
        api.parent.child.request("GET", "/", dict)
    assert transport.last.url == "https://files.test/parent/child"
    assert "Authorization" not in transport.last.headers


def test_two_clients_do_not_share_an_error_map():
    """One component on two clients resolves against each client's own."""
    class First(Client):
        HOST = "https://a.test"

        @mount()
        def items(self) -> Items: ...

    class Second(First):
        ERRORS = {404: ClientMissing}

    routes = [missing("/items")]
    with pytest.raises(NotFoundError) as caught:
        First(transport=MockTransport(routes)).items.search()
    assert not isinstance(caught.value, ClientMissing)
    with pytest.raises(ClientMissing):
        Second(transport=MockTransport(routes)).items.search()


def test_a_followed_url_uses_the_client_error_map():
    class Mapped(Client):
        HOST   = "https://api.test"
        ERRORS = {403: AuthenticationError}

    transport = MockTransport([Route.json("GET", "/next", {}, 403)])
    with pytest.raises(AuthenticationError):
        Mapped(transport=transport).follow("https://api.test/next", dict)


def test_an_error_rule_can_read_the_response():
    def classify(response: Response) -> type[HTTPStatusError] | None:
        spent = RateLimit.read(response).is_exhausted
        return RateLimitError if spent else None

    class Ruled(Client):
        HOST   = "https://api.test"
        ERRORS = {403: classify}

    spent = {"X-RateLimit-Remaining": "0"}
    for headers, expected in ((spent, RateLimitError), ({}, ForbiddenError)):
        route = Route.json("GET", "/x", {}, 403, headers)
        with pytest.raises(expected):
            Ruled(transport=MockTransport([route])).request("GET", "/x", dict)


class Unresolved(Resource[dict]):
    @operation(HTTPMethod.GET, "/")
    def go(self) -> NeverImported: ...  # noqa: F821


class Broken(Client):
    HOST = "https://api.test"

    @mount()
    def bad(self) -> Unresolved: ...

    @mount()
    def worse(self) -> NeverImported: ...  # noqa: F821


def test_an_unresolvable_return_type_is_rejected(transport):
    """Dropping it would discard the body and return None."""
    with pytest.raises(DefinitionError, match="'NeverImported', which"):
        Broken(transport=transport).worse
    with pytest.raises(DefinitionError, match="NeverImported"):
        Broken(transport=transport).bad.go()


class Undeclared(Resource[dict]):
    @operation(HTTPMethod.GET, "/")
    def go(self): ...

    @operation(HTTPMethod.GET, "/")
    def nothing(self) -> None: ...


class Defaulted(Undeclared):
    MODEL = dict[str, Any]


class Modelled(Client):
    HOST = "https://api.test"

    @mount()
    def bare(self) -> Undeclared: ...

    @mount()
    def defaulted(self) -> Defaulted: ...


def test_an_operation_with_no_response_model_is_rejected():
    transport = MockTransport([Route.json("GET", "/", {"a": 1})])
    api       = Modelled(transport=transport)
    with pytest.raises(DefinitionError, match=r"Undeclared.go'.*-> None"):
        api.bare.go()
    assert transport.calls == []
    assert api.bare.nothing() is None
    assert api.defaulted.go() == {"a": 1}
    assert api.defaulted.nothing() is None


# ── Bodies ───────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("media, body, sent", [
    ("application/x-www-form-urlencoded",
     {"a": {"b": [1, True]}, "c": None, "d": "x y"},
     b"a%5Bb%5D%5B0%5D=1&a%5Bb%5D%5B1%5D=true&c=&d=x+y"),
    ("text/csv", [{"a": 1, "b": 2}], b"a,b\r\n1,2\r\n"),
    ("text/plain", "caf\u00e9", "caf\u00e9".encode()),
    ("application/octet-stream", b"\x00", b"\x00"),
    ("application/merge-patch+json", {"a": 1}, b'{"a": 1}'),
])
def test_a_body_is_written_in_its_declared_format(api, transport, media, body, sent):
    api.request("POST", "/x", dict, body=body, media_type=media)
    assert transport.last.content == sent
    assert transport.last.headers["Content-Type"] == media


# ── Pagination ───────────────────────────────────────────────────────────────

def test_a_walk_ends_with_the_last_page():
    pages = {None: (1, "b"), "b": (2, "c"), "c": (3, None)}
    walk  = paginate(pages[None], lambda page: page[1], pages.__getitem__)
    assert [number for number, _ in walk] == [1, 2, 3]


def test_a_walk_that_revisits_a_page_is_stopped():
    with pytest.raises(PaginationError, match="already visited"):
        list(paginate(1, lambda page: "same", lambda token: 2))


def test_a_walk_stops_at_its_ceiling():
    seen = []
    with pytest.raises(PaginationError, match="after 3 page"):
        for page in paginate(0, lambda n: n + 1, lambda n: n, limit=3):
            seen.append(page)
    assert seen == [0, 1, 2]


def test_a_scripted_failure_needs_a_route():
    from endpoint import ConfigurationError

    with pytest.raises(ConfigurationError, match="ends with an exception"):
        MockTransport().script(ValueError())


@pytest.mark.parametrize("given", [len, int, str.upper])
def test_a_declaration_on_a_builtin_has_no_annotations(given):
    class Counted(Resource):
        PATH, MODEL = "/books", dict
        count = operation.get("/count")(given)

    class Api(Client):
        HOST = "https://h.test"
        other = mount()(given)

    if given is len:
        assert serve(Counted, b'{"n": 1}').c.count() == {"n": 1}
    with pytest.raises(DefinitionError, match="has no return annotation"):
        Api(transport=MockTransport()).other


def returns_books(self): ...


@pytest.mark.parametrize("given, kind", [
    (operation.get("/y")(returns_books), "Operation"),
    (mount("/y")(returns_books), "Mount"),
    (property(returns_books), "property"),
])
def test_a_mount_on_another_declaration_is_refused(given, kind):
    with pytest.raises(DefinitionError, match=f"on a function, not a {kind};"):
        mount("/x")(given)


def test_a_mount_on_a_classmethod_is_kept():
    assert mount("/x")(classmethod(returns_books)).name == "returns_books"
