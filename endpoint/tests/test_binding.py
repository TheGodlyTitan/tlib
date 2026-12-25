"""Covers where an argument goes, and which declarations are refused."""
from __future__ import annotations
from dataclasses import replace
from datetime import date
from http import HTTPStatus
from itertools import chain, islice
from typing import Annotated, Any
import asyncio

import pytest

from endpoint import (
    RequestValidationError,
    ConfigurationError,
    DefinitionError,
    ForbiddenError,
    NotFoundError,
    RequestOptions,
    AsyncResource,
    PathTemplate,
    AsyncClient,
    BearerAuth,
    MemoryCache,
    RetryPolicy,
    CSVCodec,
    operation,
    Resource,
    Response,
    Client,
    Header,
    Param,
    mount,
    Query,
    Body,
    Path,
    Location,
)
from endpoint.binding import plan_binding
from endpoint.clients import CLIENT_NAMES
from endpoint.components import COMPONENT_NAMES
from endpoint.operations.pages import page_items
from endpoint.testing import (
    AsyncMockTransport,
    check_operations,
    list_operations,
    MockTransport,
    Route,
)

from library import BLOCKING, HOST, serve


type Size    = Annotated[int, Query("pageSize")]
type Trace   = Annotated[str, Header("X-Trace")]
type Key     = Annotated[str, Path("id")]
type Payload = Annotated[dict[str, Any], Body()]
type Options = RequestOptions | None


# ── Markers ──────────────────────────────────────────────────────────────────

def test_a_location_reads_as_the_request_part_it_names():
    assert {each.name: each.value for each in Location} == {
        "PATH":   "path",
        "QUERY":  "query",
        "HEADER": "header",
        "BODY":   "body",
    }


def test_a_marker_is_found_in_a_union_an_alias_and_both():
    class Items(Resource[dict]):
        @operation.post("/{id}")
        def aliased(
            self, key: Key, size: Size, trace: Trace, data: Payload,
        ) -> dict: ...

        @operation.post("/{id}")
        def optional(
            self,
            key:   Annotated[str, Path("id")] | None        = None,
            size:  Annotated[int, Query("pageSize")] | None = None,
            trace: Annotated[str, Header("X-Trace")] | None = None,
            data:  Annotated[dict[str, Any], Body()] | None = None,
        ) -> dict: ...

        @operation.post("/{id}")
        def both(
            self,
            key:   Key | None     = None,
            size:  Size | None    = None,
            trace: Trace | None   = None,
            data:  Payload | None = None,
        ) -> dict: ...

    api = serve(Items)
    for call in (api.c.aliased, api.c.optional, api.c.both):
        call("one", 5, "t", {"a": 1})
        sent = api.transport.last
        assert (sent.path, sent.query) == ("/one", (("pageSize", "5"),))
        assert (sent.headers["X-Trace"], sent.json()) == ("t", {"a": 1})


def test_aliased_options_are_not_sent():
    class Items(Resource[dict]):
        @operation.get("/")
        def list(self, options: Options = None) -> dict: ...

    api = serve(Items)
    api.c.list(RequestOptions(timeout=3))
    assert api.transport.last.query == ()
    assert api.transport.last.timeout == 3


@pytest.mark.parametrize("default", [
    RequestOptions(timeout=60),
    RequestOptions(headers={"X-Trace": "1"}),
    {"timeout": 60},
], ids=["timeout", "headers", "mapping"])
def test_a_default_for_options_that_would_be_dropped_is_refused(default):
    class Patient(Resource[dict]):
        @operation.get("/")
        def get(self, options: RequestOptions = default) -> dict: ...

    with pytest.raises(DefinitionError, match="must default to None"):
        serve(Patient).c.get()


@pytest.mark.parametrize("default", [
    None, ..., RequestOptions(),
], ids=["none", "ellipsis", "empty"])
def test_a_default_for_options_that_says_nothing_is_accepted(default):
    class Plain(Resource[dict]):
        @operation.get("/")
        def get(self, options: RequestOptions | None = default) -> dict: ...

    api = serve(Plain)
    api.c.get()
    api.c.get(options=RequestOptions(timeout=3))
    assert api.transport.last.timeout == 3


def test_a_second_request_options_parameter_is_refused():
    class Items(Resource[dict]):
        @operation.get("/")
        def list(
            self,
            first:  RequestOptions | None = None,
            second: Options               = None,
        ) -> dict: ...

    with pytest.raises(DefinitionError, match="twice.*'first' and 'second'"):
        serve(Items).c.list()


def test_a_union_of_two_markers_is_refused():
    class Items(Resource[dict]):
        @operation.get("/")
        def list(
            self,
            size: Annotated[int, Query("a")] | Annotated[str, Query("b")],
        ) -> dict: ...

    with pytest.raises(
        DefinitionError, match="list' annotates 'size'.*two parameter markers",
    ):
        serve(Items).c.list(1)


@pytest.mark.parametrize("annotation", ["Missing", "RequestOptions.Missing"])
def test_an_annotation_that_cannot_be_resolved_is_refused(annotation):
    def find(self, ids): ...

    find.__annotations__ = {"ids": annotation, "return": "dict"}
    items = type("Items", (Resource,), {"find": operation.get("/")(find)})
    with pytest.raises(DefinitionError, match="cannot be resolved"):
        serve(items).c.find(1)


type Broken = Missing  # noqa: F821


def test_an_alias_that_cannot_be_resolved_is_refused():
    class Items(Resource[dict]):
        @operation.get("/")
        def find(self, ids: Broken) -> dict: ...

    with pytest.raises(DefinitionError, match="type alias"):
        serve(Items).c.find(1)


@pytest.mark.parametrize("path, first, second", [
    ("/{id}", Path("id"), Path("id")),
    ("/", Query("q"), Query("q")),
    ("/", Header("X-A"), Header("x-a")),
])
def test_two_parameters_may_not_share_a_wire_name(path, first, second):
    class Items(Resource[dict]):
        @operation.get(path)
        def get(self, a: Any, b: Any) -> dict: ...

    Items.get.fn.__annotations__.update(
        a=Annotated[str, first], b=Annotated[str, second],
    )
    with pytest.raises(DefinitionError, match="both 'a' and 'b'"):
        serve(Items).c.get("1", "2")

def plan_for(fn):
    return plan_binding(fn, PathTemplate.parse("/"))


def test_var_keyword_is_refused():
    def op(self, **extra: str) -> None: ...

    with pytest.raises(DefinitionError, match="must each be named"):
        plan_for(op)


def test_query_names_differ_by_case():
    def op(self, q: str, Q: str) -> None: ...

    assert [spec.wire for spec in plan_for(op).query] == ["q", "Q"]


def test_a_marker_class_and_a_note_around_an_alias_count():
    def op(
        self,
        a:       Annotated[str, Header],
        c:       Annotated[str, Query("x"), Query("y")],
        b:       Annotated[Annotated[str, Query("bee")] | None, "note"] = None,
        options: Annotated[RequestOptions | None, "note"] = None,
    ) -> None: ...

    plan  = plan_for(op)
    specs = (*plan.query, *plan.headers)
    assert [spec.wire for spec in specs] == ["x", "bee", "a"]
    assert plan.options == "options"


@pytest.mark.parametrize("given", [
    {"alias": "wrapper"}, {"alias": ""}, {"alias": "multipart/form-data"},
])
def test_a_body_refuses_a_wire_name(given):
    with pytest.raises(DefinitionError, match="no wire name"):
        Body(**given)


class BareMarkerClass(Resource[dict]):
    @operation.get("/a")
    def get(self, size: Annotated[int, Param] = 1) -> dict: ...


class BareMarkerInstance(Resource[dict]):
    @operation.get("/a")
    def get(
        self, size: Annotated[int, Param(alias="per_page")] = 1,
    ) -> dict: ...


@pytest.mark.parametrize("component", [BareMarkerClass, BareMarkerInstance])
def test_a_marker_that_names_no_place_is_refused(component):
    api = serve(component)
    with pytest.raises(DefinitionError, match="Param.*names no place"):
        check_operations(api)
    with pytest.raises(DefinitionError, match="Param.*names no place"):
        api.c.get()


class Filter(Param):
    @property
    def location(self) -> Location:
        return Location.QUERY


class Filtered(Resource[dict]):
    @operation.get("/a")
    def get(self, q: Annotated[str | None, Filter()] = None) -> dict: ...


def test_a_query_marker_that_is_not_a_query_is_refused():
    api = serve(Filtered)
    with pytest.raises(DefinitionError, match="does not subclass Query"):
        check_operations(api)
    with pytest.raises(DefinitionError, match="does not subclass Query"):
        api.c.get("v")


# ── Arguments ────────────────────────────────────────────────────────────────

class Things(Resource[dict]):
    @operation.get("/")
    def list(self, cls: str = "x", *, limit: int = 5) -> dict: ...

    @operation.get("/named")
    def named(this, self: str) -> dict: ...  # noqa: N805


def test_a_receiver_is_known_by_its_place_and_not_its_name():
    api = serve(Things)
    api.c.list(cls="card")
    assert api.transport.last.query_map["cls"] == ["card"]
    api.c.named("me")
    assert api.transport.last.query == (("self", "me"),)


def test_an_argument_error_names_the_operation():
    api = serve(Things)
    with pytest.raises(RequestValidationError, match=r"^Things\.list: .*'nope'"):
        api.c.list(nope=1)
    with pytest.raises(RequestValidationError, match=r"^Things\.named: miss"):
        api.c.named()


def test_a_keyword_only_argument_is_not_taken_by_position():
    api = serve(Things)
    with pytest.raises(RequestValidationError, match=r"takes 1 positional"):
        api.c.list("x", 9)
    api.c.list(limit=9)
    assert ("limit", "9") in api.transport.last.query


# ── Bound Values ─────────────────────────────────────────────────────────────

class Days(Resource[dict]):
    PATH = "/days"

    @operation.get("/{day}")
    def get(
        self, day: Annotated[Any, Path(encoder=lambda d: f"{d:%Y%m%d}")],
    ) -> dict: ...


DAY = date(2026, 1, 2)


class Calendar(Resource[dict]):
    @mount()
    def days(self) -> Days: ...

    @mount(day=DAY)
    def pinned(self) -> Days: ...


def test_an_encoder_applies_however_a_value_arrives():
    api   = serve(Calendar)
    bound = serve(Calendar, bound={"day": DAY})
    api.c.days.get(DAY)
    api.c.days.bind(day=DAY).get()
    api.c.pinned.get()
    api.c.pinned.get(DAY)
    bound.c.days.get()
    paths = [*api.transport.paths(), *bound.transport.paths()]
    assert paths == ["/days/20260102"] * 5
    with pytest.raises(RequestValidationError, match="is fixed"):
        api.c.pinned.get(date(2026, 1, 3))


class Joined(Resource[dict]):
    @operation.get("/{ids}")
    def get(
        self,
        ids:  Annotated[list[int], Path(encoder=lambda v: f"p{v}")],
        each: Annotated[Any, Query(encoder=lambda v: f"q{v}")],
        tags: Annotated[list[int], Header(encoder=lambda v: f"h{v}")],
    ) -> dict: ...


@pytest.mark.parametrize("each, pairs", [
    ([5, 6], (("each", "q5"), ("each", "q6"))),
    ({"a": 5, "b": [6]}, (("each[a]", "q5"), ("each[b][0]", "q6"))),
])
def test_only_a_query_encodes_a_collection_item_by_item(each, pairs):
    api = serve(Joined)
    api.c.get(ids=[1, 2], each=each, tags=[3, 4])
    sent = api.transport.last
    assert sent.path == "/p%5B1,%202%5D"
    assert (sent.query, sent.headers["tags"]) == (pairs, "h[3, 4]")


class Data(Resource[dict]):
    PATH = "/data/{region}"

    @operation.get("/")
    def get(self) -> dict: ...


class Root(Resource[dict]):
    @mount(region="us")
    def data(self) -> Data: ...


def test_a_mount_does_not_replace_a_value_already_bound():
    api = serve(Root)
    with pytest.raises(DefinitionError, match="already bound"):
        api.c.bind(region="eu").data
    with pytest.raises(DefinitionError, match="already bound"):
        serve(Root, bound={"region": "eu"}).c.data
    api.c.bind(region="us").data.get()
    assert api.transport.last.path == "/data/us"


class Numbered(Resource[dict]):
    @mount(region="5")
    def data(self) -> Data: ...


def test_a_mount_may_fix_a_value_written_as_the_one_already_bound():
    api = serve(Numbered, bound={"region": 5})
    api.c.data.get()
    assert api.transport.last.path == "/data/5"


def test_an_overridden_path_no_longer_counts():
    class Old(Resource[dict]):
        @operation.get("/{old_id}")
        def get(self, old_id: int) -> dict: ...

        @operation.get("/x/{gone}")
        def drop(self, gone: int) -> dict: ...

    class New(Old):
        drop = None

        @operation.get("/{new_id}")
        def get(self, new_id: int) -> dict: ...

    assert New.declared_params() == {"new_id"}
    with pytest.raises(DefinitionError):
        serve(New).c.bind(old_id=1)

    def stale(self) -> Any: ...

    stale.__annotations__ = {"return": New}
    kind = type("Api", (Client,), {
        "HOST": HOST, "stale": mount(old_id=1)(stale),
    })
    with pytest.raises(DefinitionError, match="old_id"):
        kind(transport=MockTransport()).stale


def test_bind_copies_a_component_with_an_init_of_its_own():
    class Counted(Resource[dict]):
        PATH = "/{id}"

        def __init__(self) -> None:
            super().__init__()
            self.note = "made"

        @operation.get("/")
        def get(self) -> dict: ...

    class Wide(Counted):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__()

    for kind in (Counted, Wide):
        api     = serve(kind)
        mounted = api.c
        setattr(mounted, "note", "set")
        bound   = mounted.bind(id=1)
        bound.get()
        assert (bound.note, mounted.bound) == ("set", {})
        assert api.transport.last.path == "/1"


def test_a_component_reads_its_lineage_alike_attached_or_bound():
    class Files(Resource[dict]):
        HOST = "https://files.test"
        PATH = "/{id}"

        @operation.get("/")
        def get(self) -> dict: ...

    mounted = serve(Files).c
    assert mounted.bind(id=1).lineage == mounted.lineage == (Files,)
    built = Files(
        mounted.runtime, mounted.prefix, {"id": 1}, lineage=mounted.lineage[:-1],
    )
    assert built.lineage == mounted.lineage
    assert built.declared_host() == "https://files.test"


def test_request_on_a_component_with_a_host_of_its_own_sends_credentials(mode):
    base    = Resource if mode is BLOCKING else AsyncResource
    uploads = type("Uploads", (base,), {"HOST": "https://files.test"})

    def c(self): ...

    c.__annotations__ = {"return": uploads}
    transport = mode.mock(Route.json("GET", "/a", {}))
    api       = mode.library(
        transport, {"auth": BearerAuth("secret")}, c=mount()(c),
    )
    mode.run(lambda: api.c.request("GET", "/a", None))
    assert str(transport.last.url) == "https://files.test/a"
    assert transport.last.headers["Authorization"] == "Bearer secret"


# ── Mounts ───────────────────────────────────────────────────────────────────

class Entries(Resource[dict]):
    @operation.get("/")
    def get(self) -> dict: ...


class Browser(Resource[dict]):
    @mount("/{path}", path="x")
    def inner(self) -> Entries: ...

    @mount(path="/named")
    def named(self) -> Entries: ...

    @mount()
    def plain(self) -> Entries: ...

    @mount("/elsewhere")
    def elsewhere(self) -> Entries: ...


def test_a_mount_can_fix_a_placeholder_named_path():
    api = serve(Browser)
    api.c.inner.get()
    api.c.named.get()
    api.c.plain.get()
    api.c.elsewhere.get()
    assert api.transport.paths() == ["/x", "/named", "/", "/elsewhere"]


class Inherited(Resource[dict]):
    PATH = "/inherited"


class Passed(Resource[dict]): ...


def test_a_second_read_of_a_mount_parses_no_path(monkeypatch):
    class Api(Client):
        HOST = HOST

        @mount()
        def inherited(self) -> Inherited: ...

        @mount(path="/passed")
        def passed(self) -> Passed: ...

    api    = Api(transport=MockTransport())
    parsed: list[str] = []
    parse  = PathTemplate.parse

    def counting(template: str) -> PathTemplate:
        parsed.append(template)
        return parse(template)

    monkeypatch.setattr(PathTemplate, "parse", counting)
    for expected in (["/inherited"], []):
        parsed.clear()
        assert (api.inherited.prefix.template, api.passed.prefix.template) == (
            "/inherited", "/passed",
        )
        assert parsed == expected


class BrowserMixin:
    @mount()
    def browser(self) -> Browser: ...


def test_a_mixin_mount_works_on_a_client_and_on_a_component():
    class Above(BrowserMixin, Client):
        HOST = HOST

    class Below(BrowserMixin, Resource[dict]): ...

    assert type(Above(transport=MockTransport()).browser) is Browser
    assert type(serve(Below).c.browser) is Browser


# ── Refused Names And Places ─────────────────────────────────────────────────

def stub(self) -> dict: ...


@pytest.mark.parametrize("name", sorted(COMPONENT_NAMES))
def test_a_component_keeps_its_own_names(name):
    for declared in (operation.get("/")(stub), mount()(stub)):
        with pytest.raises(DefinitionError, match="Endpoint uses itself"):
            type("Items", (Resource,), {name: declared})


@pytest.mark.parametrize("name", sorted(CLIENT_NAMES))
def test_a_client_keeps_its_own_names(name):
    with pytest.raises(DefinitionError, match="Endpoint uses itself"):
        type("Api", (Client,), {name: mount()(stub)})


@pytest.mark.parametrize("name", sorted(CLIENT_NAMES | COMPONENT_NAMES))
def test_a_mixin_mount_keeps_the_names_of_both(name):
    with pytest.raises(DefinitionError, match="Endpoint uses itself"):
        type("Mixin", (), {name: mount()(stub)})


def test_the_kept_names_are_every_attribute_there_is():
    api = serve(Things)
    assert vars(api).keys() <= CLIENT_NAMES
    assert vars(api.c).keys() <= COMPONENT_NAMES
    for kept, classes in (
        (CLIENT_NAMES, (Client, AsyncClient)),
        (COMPONENT_NAMES, (Resource, AsyncResource)),
    ):
        for cls in classes:
            missed = {name for name in dir(cls) if not name.startswith("__")}
            assert not missed - kept, cls


@pytest.mark.parametrize(("written", "decorator"), [
    ("mount", mount),
    ("operation", operation),
    ("operation.get", operation.get),
    ("operation.post", operation.post),
    ("operation.put", operation.put),
    ("operation.patch", operation.patch),
    ("operation.delete", operation.delete),
])
def test_a_decorator_without_parentheses_is_refused(written, decorator):
    with pytest.raises(DefinitionError, match=f"write @{written}\\(.*parentheses"):
        decorator(stub)


@pytest.mark.parametrize("base", [Client, AsyncClient])
def test_an_operation_on_a_client_is_refused(base):
    with pytest.raises(DefinitionError, match="declare it on a Resource"):
        type("Api", (base,), {"ping": operation.get("/ping")(stub)})

    mixin = type("Mixin", (), {"ping": operation.get("/ping")(stub)})
    api   = type("Api", (mixin, base), {"HOST": HOST})
    built = api(transport=MockTransport() if base is Client else None)
    with pytest.raises(DefinitionError, match="declare it on a Resource"):
        check_operations(built)
    if base is Client:
        with pytest.raises(DefinitionError, match="declare it on a Resource"):
            built.ping()


@pytest.mark.parametrize("path", ["/{id", "/id}", "/{id-1}", "/{a}}"])
def test_a_loose_brace_is_refused(path):
    with pytest.raises(DefinitionError, match="malformed"):
        operation.get(path)(stub)


# ── Client Settings ──────────────────────────────────────────────────────────

@pytest.mark.parametrize("attributes, options", [
    ({}, {"cache": MemoryCache}),
    ({}, {"cache": object()}),
    ({}, {"retry": RetryPolicy}),
    ({}, {"retry": 3}),
    ({"CODECS": {"text/csv": CSVCodec}}, {}),
    ({"CODECS": {"text/csv": "csv"}}, {}),
    ({"CODECS": {"text/csv": b"csv"}}, {}),
])
def test_an_object_of_the_wrong_shape_is_refused(mode, attributes, options):
    with pytest.raises(ConfigurationError):
        mode.library(mode.mock(), options, **attributes)


class DecodeOnly:
    def decode(self, content, charset=None):
        return content


class Static:
    @staticmethod
    def decode(content, charset=None):
        return content

    @staticmethod
    def encode(value):
        return value


@pytest.mark.parametrize("codec", [None, DecodeOnly(), Static])
def test_a_codec_that_can_be_called_as_it_is_stays_accepted(mode, codec):
    library = mode.library(mode.mock(), CODECS={"text/x": codec})
    assert library.runtime.codecs["text/x"] is codec


# ── Component Settings ───────────────────────────────────────────────────────

@pytest.mark.parametrize("errors, match", [
    ({"404": NotFoundError}, "integer"),
    ({404: "Missing"}, "neither"),
    ({"404": None}, "integer"),
])
def test_a_components_error_map_is_checked(errors, match):
    mixin = type("Mixin", (), {"ERRORS": errors})
    for base in (Resource, AsyncResource):
        with pytest.raises(ConfigurationError, match=match):
            type("T", (base,), {"ERRORS": errors})
        with pytest.raises(ConfigurationError, match=match):
            type("T", (mixin, base), {})


@pytest.mark.parametrize("errors", [
    None,
    {404: None},
    {HTTPStatus.NOT_FOUND: NotFoundError},
    {404: lambda response: None},
    [(404, NotFoundError)],
])
def test_an_error_map_that_works_stays_accepted(errors):
    type("T", (Resource,), {"ERRORS": errors})


@pytest.mark.parametrize("host", [
    "", "files.test", "https://files.test?k=1", "https://files.test#top",
    "https://user:/SEC@h.test", "https://user:12/SEC@h.test",
    "https://u:p@ss/SEC@h.test", "user:SEC/x@h.test", "https:///SEC/x@h.test",
    "https://", "https://files.test:abc", "https://files.test:99999",
    "https://a b.test", "https://files.test ", "https://files.test/v1 ",
    "https://files.test/\n", "https://files.test:{port}", "http://[bad",
])
def test_a_components_host_is_checked(host):
    with pytest.raises(ConfigurationError, match="HOST") as error:
        type("T", (Resource,), {"HOST": host})
    assert "SEC" not in str(error.value)


@pytest.mark.parametrize("host", [
    None, "HTTPS://files.test", "https://files.test/v2/",
    "https://{region}.files.test", "https://files.test/pkg@1.2",
    "https://files.test:80/%40me", "https://[::1]:8080", "https://u:p@files.test",
    "https://files.test/{region}/a b",
])
def test_a_components_host_that_works_stays_accepted(host):
    type("T", (Resource,), {"HOST": host})


@pytest.mark.parametrize("base", [Resource, AsyncResource])
@pytest.mark.parametrize("value", [None, "", "..", b"y"])
def test_binding_a_fixed_name_to_an_unwritable_value_names_it(base, value):
    class Things(base):
        PATH = "/{kind}"

    things = Things(bound={"kind": "x"}, fixed=frozenset({"kind"}),
                    prefix=PathTemplate.parse("/{kind}"))
    with pytest.raises(DefinitionError, match="kind is fixed"):
        things.bind(kind=value)


class Unbudgeted:
    def next_delay(self, attempt, response):
        return None

    def should_retry_error(self, response, error):
        return False


class Budgeted(Unbudgeted):
    budget = None


def test_a_retry_policy_without_a_budget_is_refused(mode):
    with pytest.raises(ConfigurationError, match="budget"):
        mode.library(mode.mock(), {"retry": Unbudgeted()})


@pytest.mark.parametrize("policy", [RetryPolicy(budget=None), Budgeted()])
def test_a_retry_policy_with_a_budget_of_none_is_accepted(mode, policy):
    library = mode.library(mode.mock(), {"retry": policy})
    assert library.runtime.retry is policy


# ── Declared Operations ──────────────────────────────────────────────────────

def test_a_lower_case_method_is_sent_in_upper_case():
    class Items(Resource[dict]):
        @operation("get", "/")
        def list(self) -> dict: ...

    api = serve(Items)
    api.c.list()
    assert api.transport.last.method == "GET"
    assert Items.list.method == "GET"


@pytest.mark.parametrize("errors, match", [
    ({"404": NotFoundError}, "integer"),
    ({404: "Missing"}, "neither"),
    ({"404": None}, "integer"),
])
def test_an_operations_error_map_is_checked(errors, match):
    with pytest.raises(ConfigurationError, match=match):
        operation.get("/", errors=errors)(stub)


@pytest.mark.parametrize("errors", [
    {404: None},
    {HTTPStatus.NOT_FOUND: NotFoundError},
    {404: lambda response: None},
    [(404, NotFoundError)],
])
def test_an_operations_error_map_that_works_stays_accepted(errors):
    class Items(Resource[dict]):
        ERRORS = {404: KeyError}

        @operation.get("/", errors=errors)
        def list(self) -> dict: ...

    with pytest.raises(NotFoundError):
        serve(Items, status=404).c.list()


def test_an_operation_may_send_no_credentials():
    class Items(Resource[dict]):
        @operation.get("/open", auth=False)
        def public(self) -> dict: ...

        @operation.get("/closed")
        def private(self) -> dict: ...

    api = serve(Items, auth=BearerAuth("secret"))
    api.c.public()
    assert "Authorization" not in api.transport.last.headers
    api.c.private()
    assert api.transport.last.headers["Authorization"] == "Bearer secret"


class PlanMissing(NotFoundError): ...


class PlanItems(Resource[dict]):
    PATH = "/i"

    @operation.get("/")
    def shared(self) -> dict: ...


class StrictPlanItems(PlanItems):
    ERRORS = {404: PlanMissing}


class PlanApi(Client):
    HOST = HOST

    @mount()
    def items(self) -> PlanItems: ...

    @mount(path="/i")
    def strict(self) -> StrictPlanItems: ...


def test_one_path_under_two_components_keeps_two_plans():
    api = PlanApi(transport=MockTransport(
        fallback=lambda request: Response(404, {}, b"", request),
    ))
    with pytest.raises(NotFoundError) as first:
        api.items.shared()
    with pytest.raises(PlanMissing):
        api.strict.shared()
    assert first.type is NotFoundError
    assert [sent.url for sent in api.transport.calls] == [f"{HOST}/i"] * 2


def test_an_empty_body_needs_no_media_type():
    class Items(Resource[dict]):
        @operation.get("/x", media_type="application/json")
        def empty(self) -> dict: ...

    assert serve(Items, body=b"", kind="text/html").c.empty() is None


def walk_pages(mode, pages, *args, **kwargs):
    """Return every page of one walk, in either mode."""
    async def walk():
        return [page async for page in pages(*args, **kwargs)]

    if mode is BLOCKING:
        return [*pages(*args, **kwargs)]
    return asyncio.run(walk())


def header_walk(mode, verb, header, value, changes=dict, options=None):
    """Return the header each of three pages is sent, given `value` once.

    `changes` gives what `next_page` changes beside the page number.
    """
    base = Resource if mode is BLOCKING else AsyncResource

    def listed(self, value, n=1, options=None): ...

    listed.__annotations__ = {
        "value":   Annotated[Any, Header(header, encoder=",".join)],
        "n":       int,
        "options": RequestOptions | None,
        "return":  dict,
    }

    def next_page(page, sent):
        return {"n": sent["n"] + 1, **changes()} if sent["n"] < 3 else None

    items = type("Items", (base,), {
        "list": getattr(operation, verb)("/", next_page=next_page)(listed),
    })

    def c(self): ...

    c.__annotations__ = {"return": items}

    transport = mode.mock(*[Route.json(verb.upper(), "/", {})] * 3)
    api       = mode.library(
        transport, IDEMPOTENCY_HEADER="Idempotency-Key", c=mount()(c),
    )
    walk_pages(mode, api.c.list.pages, value, options=options)
    return [sent.headers.get(header) for sent in transport.calls]


ONE_SHOT = pytest.mark.parametrize("make", [
    lambda: (each for each in ["a", "b"]),
    lambda: map(str, ["a", "b"]),
    lambda: iter(["a", "b"]),
    lambda: chain("a", "b"),
], ids=["generator", "map", "list_iterator", "chain"])


@ONE_SHOT
@pytest.mark.parametrize("changes", [
    dict,
    lambda: {"options": RequestOptions(timeout=1)},
], ids=["same", "new_options"])
def test_every_page_of_a_walk_is_sent_an_iterator_header(mode, make, changes):
    sent = header_walk(mode, "get", "X-Fields", make(), changes)
    assert sent == ["a,b"] * 3


def test_a_header_in_new_options_replaces_an_iterator_header(mode):
    options = RequestOptions(headers={"x-fields": "c"})
    sent    = header_walk(
        mode, "get", "X-Fields", iter("ab"), lambda: {"options": options},
    )
    assert sent == ["a,b", "c", "c"]


@ONE_SHOT
@pytest.mark.parametrize("changes", [
    dict,
    lambda: {"options": RequestOptions(timeout=1)},
], ids=["same", "new_options"])
def test_an_idempotency_key_from_an_iterator_covers_the_first_page(
    mode, make, changes,
):
    key, *later = header_walk(mode, "post", "Idempotency-Key", make(), changes)
    assert key == "a,b"
    assert all(later) and len({key, *later}) == 3


def test_a_key_that_the_options_replace_covers_the_first_page(mode):
    first, *later = header_walk(
        mode, "post", "Idempotency-Key", iter("ab"),
        lambda: {"options": RequestOptions()},
        RequestOptions(headers={"Idempotency-Key": None}),
    )
    assert all(later) and len({first, *later}) == 3


def test_a_header_encoder_is_given_an_iterator_class_of_your_own_as_it_is():
    class Fields:
        def __iter__(self):
            return self

        def __next__(self):
            raise StopIteration

        def __str__(self):
            return "a,b"

    class Items(Resource[dict]):
        @operation.get(
            "/", next_page=lambda page, sent: {"n": 2} if sent["n"] == 1 else None,
        )
        def list(
            self,
            fields: Annotated[Any, Header("X-Fields", encoder=str)],
            n:      int = 1,
        ) -> dict: ...

    api = serve(Items)
    assert len([*api.c.list.pages(fields=Fields())]) == 2
    assert [sent.headers["X-Fields"] for sent in api.transport.calls] == [
        "a,b", "a,b",
    ]


def test_a_header_encoder_taking_one_item_a_page_goes_on_through_a_walk():
    class Items(Resource[dict]):
        @operation.get(
            "/", next_page=lambda page, sent: {"n": 2} if sent["n"] == 1 else None,
        )
        def list(
            self,
            marks: Annotated[Any, Header("X-Mark", encoder=next)],
            n:     int = 1,
        ) -> dict: ...

    api = serve(Items)
    assert len([*api.c.list.pages(marks=iter("ab"))]) == 2
    assert [sent.headers["X-Mark"] for sent in api.transport.calls] == ["a", "b"]


def test_a_header_encoder_taking_part_of_a_generator_a_page_does_not_start_over():
    class Items(Resource[dict]):
        @operation.get(
            "/",
            next_page=lambda page, sent: (
                {"n": sent["n"] + 1} if sent["n"] < 3 else None
            ),
        )
        def list(
            self,
            marks: Annotated[Any, Header(
                "X-Mark", encoder=lambda marks: ",".join(islice(marks, 2)),
            )],
            n:     int = 1,
        ) -> dict: ...

    api = serve(Items)
    assert len([*api.c.list.pages(marks=(x for x in "abc"))]) == 3
    assert [sent.headers["X-Mark"] for sent in api.transport.calls] == [
        "a,b", "c", "",
    ]


def other_options(page, sent):
    """Return the second page's arguments, with a header in the options."""
    if sent["n"] == 1:
        return {"n": 2, "options": RequestOptions(headers={"X-Fields": "new"})}
    return None


def other_fields(page, sent):
    """Return the second page's arguments, with another header argument."""
    return {"n": 2, "fields": ["z"]} if sent["n"] == 1 else None


@pytest.mark.parametrize("following, second", [
    (other_options, "new"),
    (other_fields, "z"),
])
def test_a_header_next_page_chose_is_not_replaced_by_the_first_page_s(
    following, second,
):
    class Items(Resource[dict]):
        @operation.get("/", next_page=following)
        def list(
            self,
            fields:  Annotated[Any, Header("X-Fields", encoder=",".join)],
            n:       int     = 1,
            options: Options = None,
        ) -> dict: ...

    api = serve(Items)
    assert len([*api.c.list.pages(fields=(x for x in "ab"))]) == 2
    assert [sent.headers["X-Fields"] for sent in api.transport.calls] == [
        "a,b", second,
    ]


def test_a_relative_next_link_is_resolved_against_the_page_that_gave_it(mode):
    base = Resource if mode is BLOCKING else AsyncResource

    def listed(self): ...

    listed.__annotations__ = {"return": dict}
    listing = operation.get("/", next_page=lambda page, sent: page.get("next"))
    items   = type("Items", (base,), {"PATH": "/items", "list": listing(listed)})

    def c(self): ...

    c.__annotations__ = {"return": items}
    transport = mode.mock(*(
        Route.json("GET", path, {"next": link})
        for path, link in (
            ("/items",       "/v2/items/p2"),
            ("/v2/items/p2", "p3"),
            ("/v2/items/p3", "?cursor=4"),
            ("/v2/items/p3", None),
        )
    ))
    api = mode.library(transport, c=mount()(c))

    async def walk() -> None:
        async for _ in api.c.list.pages():
            pass

    if mode is BLOCKING:
        list(api.c.list.pages())
    else:
        asyncio.run(walk())
    assert [sent.url for sent in transport.calls] == [
        f"{HOST}/items",
        f"{HOST}/v2/items/p2",
        f"{HOST}/v2/items/p3",
        f"{HOST}/v2/items/p3?cursor=4",
    ]


class RegionalAuth(BearerAuth):
    def apply(self, request):
        signed = super().apply(request)
        return replace(
            signed, url=signed.url.replace("library.test", "eu.library.test"),
        )


@pytest.mark.parametrize("target, options, addresses", [
    ("/moved/deep/p1", {}, [
        (f"{HOST}/items",         "Bearer key"),
        (f"{HOST}/moved/deep/p1", "Bearer key"),
        (f"{HOST}/moved/deep/p2", "Bearer key"),
    ]),
    ("/moved/deep/p1", {"cache": MemoryCache()}, [
        (f"{HOST}/items",         "Bearer key"),
        (f"{HOST}/moved/deep/p1", "Bearer key"),
        (f"{HOST}/moved/deep/p2", "Bearer key"),
    ]),
    ("https://cdn.test/moved/deep/p1", {}, [
        (f"{HOST}/items",                  "Bearer key"),
        ("https://cdn.test/moved/deep/p1", None),
        ("https://cdn.test/moved/deep/p2", None),
    ]),
    (None, {"auth": RegionalAuth("key")}, [
        ("https://eu.library.test/items", "Bearer key"),
        ("https://eu.library.test/p2",    "Bearer key"),
    ]),
])
def test_a_relative_next_link_is_resolved_against_the_url_that_answered(
    mode, target, options, addresses,
):
    def answer(request):
        if target is not None and request.url.endswith("/items"):
            return Response(302, {"Location": target}, b"", request)
        body = b"{}" if request.url.endswith("/p2") else b'{"next": "p2"}'
        return Response(200, {"Content-Type": "application/json"}, body, request)

    base = Resource if mode is BLOCKING else AsyncResource

    def listed(self): ...

    listed.__annotations__ = {"return": dict}

    listing = operation.get("/", next_page=lambda page, sent: page.get("next"))
    items   = type("Items", (base,), {"PATH": "/items", "list": listing(listed)})

    def c(self): ...

    c.__annotations__ = {"return": items}

    transport = mode.transport(fallback=answer)
    options   = {"auth": BearerAuth("key"), **options}
    api       = mode.library(transport, options, MAX_REDIRECTS=1, c=mount()(c))
    walk_pages(mode, api.c.list.pages)
    assert [
        (sent.url, sent.headers.get("Authorization"))
        for sent in transport.calls
    ] == addresses


def test_an_items_property_that_fails_keeps_its_error():
    class Page:
        @property
        def items(self) -> list[int]:
            return self.dta

    with pytest.raises(DefinitionError, match="items are") as caught:
        page_items(Page())
    assert "dta" in str(caught.value.__cause__)


class Outermost(NotFoundError): ...
class Nearest(NotFoundError): ...


class Innermost(Resource[dict]):
    HOST   = "https://inner.test"
    AUTH   = True
    ERRORS = {404: Nearest}

    @operation.get("/")
    def get(self) -> dict: ...


class Surrounding(Resource[dict]):
    HOST   = "https://outer.test"
    AUTH   = False
    ERRORS = {404: Outermost}

    @mount(path="/in")
    def inner(self) -> Innermost: ...


def test_the_nearest_host_auth_and_errors_win():
    api = serve(Surrounding, status=404, auth=BearerAuth("secret"))
    with pytest.raises(NotFoundError) as caught:
        api.c.inner.get()
    assert type(caught.value) is Nearest
    assert api.transport.last.url == "https://inner.test/in"
    assert api.transport.last.headers["Authorization"] == "Bearer secret"


def test_an_error_map_adds_to_the_one_it_inherits():
    class Outdated(NotFoundError): ...
    class Current(NotFoundError): ...

    class Parent(Resource[dict]):
        ERRORS = {404: Outdated, 403: ForbiddenError}

    class Child(Parent):
        ERRORS = {404: Current}

    assert Child.error_map() == {404: Current, 403: ForbiddenError}


def test_a_components_own_request_sends_what_it_is_given(mode):
    class Absent(NotFoundError): ...

    class Posted(Resource[dict] if mode is BLOCKING else AsyncResource[dict]):
        PATH   = "/items"
        ERRORS = {404: Absent}

    def items(self) -> Posted: ...
    items.__annotations__ = {"return": Posted}

    transport = mode.mock(routes=[Route.json("POST", "/items/x", {}, 404)])
    api       = mode.library(
        transport, IDEMPOTENCY_HEADER="Idempotency-Key", items=mount()(items),
    )
    with pytest.raises(Absent):
        mode.run(lambda: api.items.request(
            "POST", "/x", dict,
            params     = {"q": 1},
            headers    = {"X-Trace": "t"},
            body       = {"a": 1},
            media_type = "application/x-www-form-urlencoded",
            options    = RequestOptions(idempotency_key="k"),
        ))
    sent = transport.last
    assert sent.query == (("q", "1"),)
    assert sent.headers["X-Trace"] == "t"
    assert sent.headers["Idempotency-Key"] == "k"
    assert sent.content == b"a=1"


@pytest.mark.parametrize("path, match", [
    ("/{bad", "malformed"),
    ("/{a}/{a}", "repeats"),
    ("/x?y={z}", "query"),
])
def test_a_broken_mount_path_is_refused_with_its_class(path, match):
    with pytest.raises(DefinitionError, match=match):
        class Api(Client):
            @mount(path=path)
            def entries(self) -> Entries: ...


class Listed[T](Resource[T]):
    @operation.get("/listed")
    def get(self) -> dict: ...


class AwaitedEntries(AsyncResource[dict]):
    @operation.get("/")
    async def get(self) -> dict: ...


type EntriesAlias = Entries
type AliasOfAlias = EntriesAlias
type FilledAlias  = Listed[dict]
type AwaitedAlias = AwaitedEntries


@pytest.mark.parametrize("named, path", [
    (EntriesAlias, "/a"),
    (AliasOfAlias, "/a"),
    (FilledAlias, "/a/listed"),
    (AwaitedAlias, "/a"),
])
def test_a_mount_follows_a_type_alias_to_its_component(named, path):
    def entries(self): ...

    entries.__annotations__ = {"return": named}
    awaited   = named is AwaitedAlias
    base      = AsyncClient if awaited else Client
    declared  = mount(path="/a")(entries)
    kind      = type("Api", (base,), {"HOST": HOST, "entries": declared})
    answer    = Route.json("GET", path, {})
    transport = AsyncMockTransport([answer]) if awaited else MockTransport([answer])
    api       = kind(transport=transport)
    check_operations(api)
    assert [each.path for each in list_operations(api)] == [path]
    call = api.entries.get()
    if awaited:
        asyncio.run(call)
    assert transport.paths() == [path]


type SelfAlias          = SelfAlias
type UnionAlias         = Entries | None
type NoneAlias          = None
type UnknownAlias       = NoSuchComponent  # noqa: F821
type GenericAlias[T]    = Listed[T]
type AliasOfGenericUsed = GenericAlias[dict]


@pytest.mark.parametrize("named, match", [
    (SelfAlias, "returns SelfAlias, which is not a Resource"),
    (UnionAlias, "returns UnionAlias, which is not a Resource"),
    (NoneAlias, "returns NoneAlias, which is not a Resource"),
    (UnknownAlias, "cannot be resolved at runtime"),
    (GenericAlias, "generic `type` alias"),
    (GenericAlias[dict], "generic `type` alias"),
    (AliasOfGenericUsed, "generic `type` alias"),
])
def test_a_type_alias_a_mount_cannot_follow_is_refused(named, match):
    def entries(self): ...

    entries.__annotations__ = {"return": named}
    kind = type("Api", (Client,), {"HOST": HOST, "entries": mount()(entries)})
    with pytest.raises(DefinitionError, match=match):
        kind(transport=MockTransport()).entries


class Sifted(Resource[dict]):
    @operation.get("/")
    def get(
        self,
        filters: Annotated[Any, Query(spread=True, send_none=True)] = None,
    ) -> dict: ...


def test_a_spread_argument_left_none_sends_no_parameter_of_its_own():
    api = serve(Sifted)
    api.c.get()
    api.c.get(None)
    assert [call.query for call in api.transport.calls] == [(), ()]


def test_send_none_sends_a_plain_name_empty():
    class Items(Resource[dict]):
        @operation.get("/")
        def find(
            self,
            cursor: Annotated[str | None, Query(send_none=True)] = None,
            size:   int | None                                  = None,
        ) -> dict: ...

    api = serve(Items)
    api.c.find()
    assert api.transport.last.query == (("cursor", ""),)


@pytest.mark.parametrize("raw", [
    b"token=hunter2",
    b"\xff hunter2",
    b"",
    b"9" * 5000,
    b"[" * 100000,
], ids=["text", "undecodable", "empty", "digits", "nested"])
def test_spread_bytes_that_are_not_json_are_refused_without_their_text(raw):
    api = serve(Sifted)
    with pytest.raises(RequestValidationError, match="got bytes") as caught:
        api.c.get(raw)
    assert "hunter2" not in str(caught.value)
    assert caught.value.__context__ is caught.value.__cause__ is None
    api.c.get(b'{"x": 1}')
    assert [call.query for call in api.transport.calls] == [(("x", "1"),)]


class Encoded(Resource[dict]):
    @operation.get("/")
    def get(
        self,
        filters: Annotated[Any, Query(spread=True, encoder="<{}>".format)] = None,
    ) -> dict: ...


def test_a_spread_argument_omits_none_fields_and_encodes_the_rest():
    api = serve(Encoded)
    api.c.get({"a": 1, "b": None})
    assert api.transport.last.query == (("a", "<1>"),)
