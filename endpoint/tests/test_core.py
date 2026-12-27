"""Covers the framework's own units, independent of any API.

Paths, parameter encoding, signature binding, the error map, the mount
rule. Each exercises a rule the reference clients depend on
but do not isolate.
"""
from __future__ import annotations
from typing import Annotated
from datetime import datetime, timedelta, UTC
from email.utils import format_datetime
from urllib.parse import unquote
from dataclasses import replace
from functools import partial
from time import process_time
from enum import Enum
import inspect

import pytest

from endpoint import (
    RequestValidationError,
    AsyncResource,
    AsyncClient,
    ClientOptions,
    ConfigurationError,
    DefinitionError,
    InternalServerError,
    HTTPStatusError,
    NotFoundError,
    RateLimitError,
    BearerAuth,
    ApiKeyAuth,
    XMLCodec,
    CSVCodec,
    StdlibAdapter,
    BasicAuth,
    QueryStyle,
    RequestOptions,
    Resource,
    Header,
    HTTPMethod,
    operation,
    mount,
    Response,
    Request,
    Client,
    Query,
    Path,
    Body,
)
from endpoint.errors import (
    UnprocessableEntityError,
    AuthenticationError,
    NotModifiedError,
    BadRequestError,
    ForbiddenError,
    ConflictError,
    status_error,
)
from endpoint.messages import (
    encode_segment,
    PathTemplate,
    encode_query,
    same_origin,
)
from endpoint.binding import plan_binding
from endpoint.operations import OperationOptions
from endpoint.testing import AsyncMockTransport, MockTransport, Route

from library import BLOCKING, HOST


# ── Path Templates ───────────────────────────────────────────────────────────

@pytest.mark.parametrize("declared, expected", [
    ("/servers",       "/servers"),
    ("servers",        "/servers"),
    ("/servers/",      "/servers/"),
    ("/",              "/"),
    ("",               "/"),
])
def test_paths_are_normalised(declared, expected):
    assert PathTemplate.parse(declared).template == expected


def test_placeholders_are_collected():
    template = PathTemplate.parse("/a/{one}/b/{two}")
    assert template.params == frozenset({"one", "two"})


def test_a_malformed_placeholder_is_rejected():
    with pytest.raises(DefinitionError, match="malformed placeholder"):
        PathTemplate.parse("/a/{not-an-identifier}")


def test_a_repeated_placeholder_is_rejected():
    with pytest.raises(DefinitionError, match="repeats the placeholder"):
        PathTemplate.parse("/a/{id}/b/{id}")


def test_every_repeated_placeholder_is_listed_in_order():
    with pytest.raises(DefinitionError, match=r"placeholder\(s\) b, z;"):
        PathTemplate.parse("/{z}/{b}/{a}/{z}/{b}")


def test_a_path_of_many_placeholders_is_parsed_at_once():
    names = [f"p{at}" for at in range(20_000)]
    path  = "".join(f"/{{{name}}}" for name in names)
    start = process_time()
    assert list(PathTemplate.parse(path)) == names
    # Some 20 milliseconds, and several seconds if the time is quadratic.
    assert process_time() - start < 1


def test_joining_preserves_both_parameter_sets():
    parent = PathTemplate.parse("/servers/{server_id}")
    child  = PathTemplate.parse("/worlds/{world_id}")
    joined = parent.join(child)

    assert joined.template == "/servers/{server_id}/worlds/{world_id}"
    assert joined.params   == frozenset({"server_id", "world_id"})


def test_joining_rejects_a_colliding_placeholder():
    with pytest.raises(DefinitionError, match="both declare"):
        PathTemplate.parse("/a/{id}").join(PathTemplate.parse("/b/{id}"))


def test_joining_the_root_is_a_no_op():
    parent = PathTemplate.parse("/servers")
    assert parent.join(PathTemplate.parse("/")).template == "/servers"


def test_render_rejects_a_missing_value():
    with pytest.raises(RequestValidationError, match="missing a value"):
        PathTemplate.parse("/a/{id}").render({})


def test_render_rejects_a_none_value():
    with pytest.raises(RequestValidationError, match="missing a value"):
        PathTemplate.parse("/a/{id}").render({"id": None})


def test_render_ignores_extra_values():
    rendered = PathTemplate.parse("/a/{id}").render({"id": 1, "spare": 2})
    assert rendered == "/a/1"


def test_a_slash_in_an_id_stays_one_segment():
    """An id containing ``/`` must not widen the path it fills."""
    assert PathTemplate.parse("/items/{id}").render({"id": "a/b"}) == (
        "/items/a%2Fb"
    )


def test_reserved_characters_are_encoded():
    rendered = PathTemplate.parse("/q/{term}").render({"term": "a b?c#d%e"})
    assert rendered == "/q/a%20b%3Fc%23d%25e"


def test_a_placeholder_name_may_start_with_an_underscore_and_hold_digits():
    assert PathTemplate.parse("/{_a}/{v2}").params == frozenset({"_a", "v2"})


def test_repeated_trailing_slashes_become_one():
    assert PathTemplate.parse("/a//").template == "/a/"


def test_render_names_every_missing_value():
    with pytest.raises(RequestValidationError, match="value for a, b"):
        PathTemplate.parse("/{b}/{a}").render({})


def test_a_value_refused_as_a_segment_is_named():
    with pytest.raises(RequestValidationError, match="'id' cannot be sent"):
        PathTemplate.parse("/{id}").render({"id": ".."})


# ── Segment Encoding ─────────────────────────────────────────────────────────

@pytest.mark.parametrize("value, expected", [
    ("plain",            "plain"),
    ("minecraft:apple",  "minecraft:apple"),
    ("a:@!$&'()*+,;=b",  "a:@!$&'()*+,;=b"),
    ("a/b",              "a%2Fb"),
    ("a b",              "a%20b"),
    ("a?b",              "a%3Fb"),
    ("a#b",              "a%23b"),
    ("100%",             "100%25"),
    (42,                 "42"),
    (True,               "true"),
    (False,              "false"),
])
def test_segment_encoding(value, expected):
    assert encode_segment(value) == expected


@pytest.mark.parametrize("value", [
    "..\\admin", "a\\..\\b", "a/..\\b", ".\\a", "a\\..", "..;", "..;v=1", "..?",
    "..#x", "a/.. ", ".. ", ". /a",
])
def test_a_segment_a_server_may_climb_on_is_refused(value):
    """Some servers read a backslash as a slash, or cut a part short."""
    with pytest.raises(RequestValidationError, match="not a path value"):
        encode_segment(value)


@pytest.mark.parametrize("value", [
    "a\\b", "C:\\dir\\", "\\\\server\\share", "...", "..a", "a..", "v1;x=..", "a?b",
    "..%5Cadmin", " a ",
])
def test_a_segment_no_server_climbs_on_reads_back(value):
    assert unquote(encode_segment(value)) == value


# ── Query Encoding ───────────────────────────────────────────────────────────

@pytest.mark.parametrize("style, expected", [
    (QueryStyle.REPEAT,  [("id", "1"), ("id", "2")]),
    (QueryStyle.COMMA,   [("id", "1,2")]),
    (QueryStyle.SPACE,   [("id", "1 2")]),
    (QueryStyle.BRACKET, [("id[]", "1"), ("id[]", "2")]),
    (QueryStyle.INDEXED, [("id[0]", "1"), ("id[1]", "2")]),
])
def test_collection_query_styles(style, expected):
    assert encode_query("id", [1, 2], style) == expected


def test_an_empty_collection_emits_nothing():
    assert encode_query("id", [], QueryStyle.REPEAT) == []


def test_a_scalar_ignores_the_style():
    assert encode_query("id", 7, QueryStyle.COMMA) == [("id", "7")]


def test_booleans_render_lowercase_in_a_query():
    assert encode_query("flag", True, QueryStyle.REPEAT) == [("flag", "true")]


# ── Signature Binding ────────────────────────────────────────────────────────

def plan_for(fn, path="/"):
    return plan_binding(fn, PathTemplate.parse(path))


def test_a_name_matching_a_placeholder_becomes_a_path_parameter():
    def op(self, server_id: str) -> None: ...

    plan = plan_for(op, "/servers/{server_id}")
    assert [spec.name for spec in plan.path] == ["server_id"]
    assert plan.query == ()


def test_an_unmatched_name_becomes_a_query_parameter():
    def op(self, limit: int = 20) -> None: ...

    plan = plan_for(op)
    assert [spec.name for spec in plan.query] == ["limit"]


def test_a_parameter_named_body_becomes_the_body():
    def op(self, body: dict) -> None: ...

    plan = plan_for(op)
    assert plan.body is not None
    assert plan.body.name == "body"


def test_an_explicit_marker_overrides_inference():
    def op(self, limit: Annotated[int, Path()] = 1) -> None: ...

    plan = plan_for(op, "/x/{limit}")
    assert [spec.name for spec in plan.path] == ["limit"]


def test_a_path_marker_naming_no_placeholder_is_rejected():
    def op(self, nope: Annotated[str, Path()]) -> None: ...

    with pytest.raises(DefinitionError, match="declares no"):
        plan_for(op, "/x")


def test_an_alias_renames_the_wire_parameter():
    def op(self, page_size: Annotated[int, Query(alias="per_page")] = 10) -> None: ...

    plan = plan_for(op)
    assert plan.query[0].wire == "per_page"


def test_a_header_parameter_reads_underscores_as_hyphens():
    def op(self, if_match: Annotated[str, Header()] = "") -> None: ...

    plan = plan_for(op)
    assert plan.headers[0].wire == "if-match"


def test_every_underscore_of_a_name_is_a_hyphen_and_an_alias_is_kept():
    def op(
        self,
        x_api_key: Annotated[str, Header()]        = "",
        tag:       Annotated[str, Header("X_Tag")] = "",
    ) -> None: ...

    plan = plan_for(op)
    assert [spec.wire for spec in plan.headers] == ["x-api-key", "X_Tag"]


def test_many_keywords_are_not_each_searched_for():
    class Unsearched(tuple):
        def __contains__(self, name):
            raise AssertionError("searched one name at a time")

    names  = [f"p{at}" for at in range(200)]
    listed = ", ".join(names)
    scope  = {}
    exec(f"def op(self, *, {listed}): ...", scope)
    plan  = plan_for(scope["op"])
    given = dict.fromkeys(names, "x")
    held  = replace(plan, accepted=Unsearched(plan.accepted))
    assert held.arguments((), given) == given

    with pytest.raises(RequestValidationError) as error:
        plan.arguments((), {**given, "nope": 1})
    assert str(error.value).endswith(
        f"unexpected argument 'nope'; declared: {listed}",
    )


def test_var_positional_is_rejected():
    def op(self, *args: str) -> None: ...

    with pytest.raises(DefinitionError, match="must each be named"):
        plan_for(op)


def test_two_bodies_are_rejected():
    def op(
        self,
        body:  Annotated[dict, Body()],
        other: Annotated[dict, Body()],
    ) -> None: ...

    with pytest.raises(DefinitionError, match="more than one body"):
        plan_for(op)


def test_arguments_merge_positional_and_keyword():
    def op(self, a: int, b: int = 2, c: int = 3) -> None: ...

    plan   = plan_for(op)
    values = plan.arguments((1,), {"c": 9})
    assert values == {"a": 1, "b": 2, "c": 9}


def test_too_many_positional_arguments_are_rejected():
    def op(self, a: int) -> None: ...

    with pytest.raises(RequestValidationError, match="argument"):
        plan_for(op).arguments((1, 2), {})


def test_a_duplicated_argument_is_rejected():
    def op(self, a: int) -> None: ...

    with pytest.raises(RequestValidationError, match="both by position"):
        plan_for(op).arguments((1,), {"a": 2})


def test_only_a_path_argument_is_left_to_a_bound_value():
    def op(
        self,
        region: Annotated[str, Query()],
        key:    Annotated[str, Path("id")],
    ) -> None: ...

    plan  = plan_for(op, "/{id}")
    given = plan.arguments((), {"region": "eu"}, {"id": "1"})
    assert given == {"region": "eu"}
    with pytest.raises(RequestValidationError, match="region"):
        plan.arguments((), {}, {"id": "1", "region": "us"})


# ── Error Mapping ────────────────────────────────────────────────────────────

@pytest.mark.parametrize("status, expected", [
    (304, NotModifiedError),
    (400, BadRequestError),
    (401, AuthenticationError),
    (403, ForbiddenError),
    (404, NotFoundError),
    (409, ConflictError),
    (422, UnprocessableEntityError),
    (429, RateLimitError),
])
def test_each_mapped_status_resolves(status, expected):
    assert status_error(status) is expected


def test_an_unmapped_5xx_falls_back_to_internal_server_error():
    assert status_error(503) is InternalServerError


def test_an_unmapped_status_falls_back_to_the_base():
    assert status_error(418) is HTTPStatusError


def test_retry_after_reads_the_header():
    from endpoint import RateLimitError

    response = Response(status_code=429, headers={"retry-after": "12"})
    error    = RateLimitError("rate limited", response)
    assert error.retry_after == 12.0


@pytest.mark.parametrize("sent, seconds", [
    ("Wed, 21 Oct 2026 07:27:30 GMT", 30.0),
    ("Wed, 21 Oct 2026 07:29:00 GMT", 0.0),
])
def test_retry_after_reads_a_date_against_the_response_date(sent, seconds):
    from endpoint import RateLimitError

    response = Response(429, {
        "retry-after": "Wed, 21 Oct 2026 07:28:00 GMT", "date": sent,
    })
    assert RateLimitError("rate limited", response).retry_after == seconds


def test_retry_after_reads_a_date_against_the_clock_without_one():
    soon  = datetime.now(UTC) + timedelta(seconds=60)
    delay = Response(429, {
        "retry-after": format_datetime(soon, usegmt=True),
    }).retry_after
    assert 55 < delay <= 60


# ── Refused Mounts ───────────────────────────────────────────────────────────

def test_a_mount_without_a_return_annotation_is_rejected():
    class Parent(Client):
        HOST = "https://x.test"

        @mount()
        def thing(self): ...

    with pytest.raises(DefinitionError, match="no return annotation"):
        Parent(transport=MockTransport()).thing


def test_a_mount_returning_a_non_component_is_rejected():
    class Parent(Client):
        HOST = "https://x.test"

        @mount()
        def thing(self) -> dict: ...

    with pytest.raises(DefinitionError, match="not a Resource or AsyncResource"):
        Parent(transport=MockTransport()).thing


# ── Mode Mismatch ────────────────────────────────────────────────────────────

def test_an_async_def_on_a_blocking_component_is_rejected():
    with pytest.raises(DefinitionError, match="Bad.go is declared `async def`"):
        class Bad(Resource[dict]):
            @operation.get("/")
            async def go(self) -> dict: ...


class BlockingOrders(Resource[dict]):
    @mount()
    def lines(self) -> AwaitedLines: ...


class AwaitedOrders(AsyncResource[dict]): ...


class AwaitedLines(AsyncResource[dict]): ...


class BlockingShop(Client):
    HOST = "https://x.test"

    @mount()
    def mixed(self) -> AwaitedOrders: ...

    @mount()
    def orders(self) -> BlockingOrders: ...


class AwaitedShop(AsyncClient):
    HOST = "https://x.test"

    @mount()
    def mixed(self) -> BlockingOrders: ...


@pytest.mark.parametrize("read, message", [
    (lambda: BlockingShop(transport=MockTransport()).mixed,
     "AwaitedOrders, whose calls are awaited, on BlockingShop, "
     "whose calls are blocking"),
    (lambda: AwaitedShop(transport=AsyncMockTransport()).mixed,
     "BlockingOrders, whose calls are blocking, on AwaitedShop, "
     "whose calls are awaited"),
    (lambda: BlockingShop(transport=MockTransport()).orders.lines,
     "AwaitedLines, whose calls are awaited, on BlockingOrders, "
     "whose calls are blocking"),
])
def test_a_component_of_the_other_mode_is_rejected(read, message):
    with pytest.raises(DefinitionError, match=message):
        read()


# ── Method Decorators ────────────────────────────────────────────────────────

@pytest.mark.parametrize("method", ["GET", "POST", "PUT", "PATCH", "DELETE"])
def test_a_named_method_declares_what_the_general_form_does(method):
    def go(self, item: int) -> dict: ...

    options = {"status": 202, "retry": False, "headers": {"X-A": "1"}}
    named   = getattr(operation, method.lower())("/{item}", **options)(go)
    general = operation(method, "/{item}", **options)(go)
    assert vars(named) == vars(general)


def test_a_named_method_works_below_an_operation_of_that_name():
    class Things(Resource[dict]):
        @operation.delete("/{item}")
        def delete(self, item: int) -> None: ...

        @operation.delete("/all")
        def clear(self) -> None: ...

    assert Things.delete.method == Things.clear.method == "DELETE"


def test_operation_options_match_the_general_form():
    """Annotations too, or a named method would refuse what it accepts."""
    accepted = inspect.signature(operation).parameters
    declared = {
        name: hint.__forward_arg__
        for name, hint in OperationOptions.__annotations__.items()
    }
    assert declared == {
        name: parameter.annotation for name, parameter in accepted.items()
        if name not in ("method", "path")
    }


# ── Components Outside A Client ──────────────────────────────────────────────

def test_an_unmounted_component_refuses_to_send():
    class Thing(Resource[dict]):
        @operation(HTTPMethod.GET, "/")
        def go(self) -> dict: ...

    with pytest.raises(ConfigurationError, match="not mounted"):
        Thing().go()


def test_a_clients_own_settings_win_over_the_defaults(mode):
    own       = XMLCodec(lists=("entry",))
    transport = mode.mock(Route.json("GET", "/x", {}))
    library   = mode.library(
        transport, {"params": {"v": "2"}},
        QUERY_PARAMS = {"v": "1"},
        CODECS       = {"application/xml": own},
    )
    assert library.runtime.codecs["application/xml"] is own
    mode.run(lambda: library.request("GET", "/x", dict))
    assert transport.last.query == (("v", "2"),)


def test_a_bound_value_is_kept_and_fills_the_clients_own_url():
    bound   = {"book_id": 1}
    library = BLOCKING.library(BLOCKING.mock(), {"bound": bound})
    bound["book_id"] = 2
    assert library.url_for("/books/{book_id}", {}) == f"{HOST}/books/1"


def test_a_client_without_a_host_is_rejected():
    class Hostless(Client): ...

    with pytest.raises(ConfigurationError, match="no host"):
        Hostless(transport=MockTransport())


def test_a_codec_key_is_matched_without_its_parameters(mode):
    codec   = XMLCodec()
    library = mode.library(mode.mock(), CODECS={"Text/X; charset=utf-8": codec})
    assert library.runtime.codecs["text/x"] is codec


def test_a_bare_codec_key_wins_over_one_with_parameters(mode):
    bare, long = XMLCodec(), XMLCodec()
    codecs     = {"text/x": bare, "text/x; version=1": long}
    library    = mode.library(mode.mock(), CODECS=codecs)
    assert library.runtime.codecs["text/x"] is bare


@pytest.mark.parametrize("bare", ["text/x", "Text/X", "text/x "])
@pytest.mark.parametrize("bare_first", [True, False])
def test_a_bare_codec_key_wins_however_it_is_written(mode, bare, bare_first):
    wanted, other = XMLCodec(), XMLCodec()
    pairs         = [(bare, wanted), ("text/x; v=1", other)]
    codecs        = dict(pairs if bare_first else reversed(pairs))
    library       = mode.library(mode.mock(), CODECS=codecs)
    assert library.runtime.codecs["text/x"] is wanted


@pytest.mark.parametrize("exact_first", [True, False])
def test_an_exact_codec_key_wins_over_a_padded_one(mode, exact_first):
    wanted, other = XMLCodec(), XMLCodec()
    pairs         = [("Text/X", wanted), ("text/x ", other)]
    codecs        = dict(pairs if exact_first else reversed(pairs))
    library       = mode.library(mode.mock(), CODECS=codecs)
    assert library.runtime.codecs["text/x"] is wanted


@pytest.mark.parametrize("parent, child", [
    ("text/x", "Text/X; v=1"), ("Text/X; v=1", "text/x"), ("text/x", "text/x "),
])
def test_a_subclass_codec_key_replaces_a_parents(parent, child):
    old, new = CSVCodec(), CSVCodec()

    class One(Client):
        HOST, CODECS = "https://a.test", {parent: old}

    class Two(One):
        CODECS = {child: new}

    assert Two(transport=MockTransport()).runtime.codecs["text/x"] is new


def test_a_subclass_codec_wins_in_any_case():
    a, b, c = CSVCodec(), CSVCodec(), CSVCodec()

    class One(Client):
        HOST, CODECS = "https://a.test", {"text/x": a}

    class Two(One):
        CODECS = {"Text/X": b}

    class Three(Two):
        CODECS = {"text/x": c}

    assert Three(transport=MockTransport()).runtime.codecs["text/x"] is c


def test_an_empty_host_is_not_replaced_by_the_class_host(mode):
    with pytest.raises(ConfigurationError, match="no host"):
        mode.library(mode.mock(), {"host": ""})


def test_an_adapter_class_attribute_must_be_a_class(mode):
    with pytest.raises(ConfigurationError, match="takes a class"):
        mode.library(mode.mock(), ADAPTER=StdlibAdapter())


def test_an_adapter_class_attribute_may_be_a_factory(mode):
    factory = partial(StdlibAdapter)
    library = mode.library(mode.mock(), ADAPTER=factory)
    assert isinstance(library.runtime.adapter, StdlibAdapter)


def test_client_options_match_the_constructor():
    """Annotations too, or a widened setting would be refused by one."""
    from endpoint.clients import BaseClient

    accepted = inspect.signature(BaseClient.__init__).parameters
    expected = {
        name: parameter.annotation for name, parameter in accepted.items()
        if name not in ("self", "auth", "bound")
    }
    declared = {
        name: hint.__forward_arg__
        for name, hint in ClientOptions.__annotations__.items()
    }
    assert declared == expected


# ── Authentication ───────────────────────────────────────────────────────────

def test_bearer_auth_sets_the_header():
    request = Request(method="GET", url="https://x.test/")
    applied = BearerAuth("tok").apply(request)
    assert applied.headers["Authorization"] == "Bearer tok"


def test_api_key_auth_can_go_in_the_query():
    request = Request(method="GET", url="https://x.test/")
    applied = ApiKeyAuth("k", name="api_key", location="query").apply(request)
    assert ("api_key", "k") in applied.params


def test_api_key_auth_names_an_enum_member_by_its_value():
    class Name(str, Enum):
        KEY = "api_key"

    request = Request(method="GET", url="https://x.test/")
    applied = ApiKeyAuth("k", name=Name.KEY, location="query").apply(request)
    # A member equals its value, so only its type tells the two apart.
    assert [(type(name), name) for name, _ in applied.params] == [(str, "api_key")]


def test_basic_auth_encodes_the_pair():
    request = Request(method="GET", url="https://x.test/")
    applied = BasicAuth("user", "pass").apply(request)
    assert applied.headers["Authorization"] == "Basic dXNlcjpwYXNz"


def test_credentials_are_never_in_a_repr():
    assert "secret" not in repr(BearerAuth("secret"))
    assert "secret" not in repr(ApiKeyAuth("secret"))
    assert "secret" not in repr(BasicAuth("user", "secret"))


def test_an_empty_token_is_rejected():
    with pytest.raises(ConfigurationError, match="empty token"):
        BearerAuth("")


@pytest.mark.parametrize("first, second, expected", [
    ("https://a.test/x",      "https://a.test/y",      True),
    ("https://a.test",        "https://a.test:443/y",  True),
    ("http://a.test",         "http://a.test:80/y",    True),
    ("https://a.test",        "http://a.test",         False),
    ("https://a.test",        "https://b.test",        False),
    ("https://a.test",        "https://a.test:8443",   False),
])
def test_origin_comparison(first, second, expected):
    assert same_origin(first, second) is expected


# ── Request And Response ─────────────────────────────────────────────────────

def test_a_client_default_is_written_like_any_query_value(mode):
    params    = {"on": True, "off": None, "id": [1, 2], "raw": b"x"}
    transport = mode.mock(Route.json("GET", "/x", {}))
    library   = mode.library(transport, {"params": params})
    mode.run(lambda: library.request("GET", "/x", dict))
    assert transport.last.query == (
        ("on", "true"), ("id", "1"), ("id", "2"), ("raw", b"x"),
    )


def test_a_client_default_with_no_text_form_is_refused():
    with pytest.raises(ConfigurationError, match="'a' cannot be sent"):
        Client("https://x.test", params={"a": object()})


def test_with_params_appends_rather_than_replacing():
    request = Request(method="GET", url="https://x.test/", params=(("a", "1"),))
    merged  = request.with_params([("a", "2")])
    assert merged.params == (("a", "1"), ("a", "2"))


def test_idempotency_excludes_post_and_patch():
    assert Request(method="GET", url="u").is_idempotent is True
    assert Request(method="POST", url="u").is_idempotent is False
    assert Request(method="PATCH", url="u").is_idempotent is False


def test_an_empty_status_decodes_to_none():
    assert Response(status_code=204).json() is None


def test_a_bad_body_raises_rather_than_returning_none():
    from endpoint import ResponseDecodingError

    response = Response(status_code=200, content=b"{not json")
    with pytest.raises(ResponseDecodingError):
        response.json()
    assert response.json_or_none() is None


@pytest.mark.parametrize("url, shown", [
    ("https://user:pw@h.test/x?key=s", "https://h.test/x"),
    ("https://user:p@w@h.test:8443",   "https://h.test:8443"),
    ("https://token@h.test/x",         "https://h.test/x"),
    ("user:pw@h.test/x",               "h.test/x"),
    ("https://h.test/@user/a@b",       "https://h.test/@user/a@b"),
])
def test_no_text_form_of_a_request_shows_a_credential(url, shown):
    request = Request("GET", url)
    assert str(request) == f"GET {shown}"
    for text in (repr(request), repr(Response(200, request=request))):
        assert shown in text
        assert "pw" not in text and "p@w" not in text
        assert "token" not in text and "key=" not in text


def test_media_type_drops_its_parameters():
    response = Response(
        status_code = 200,
        headers     = {"content-type": "application/json; charset=utf-8"},
    )
    assert response.media_type == "application/json"


def test_an_unresolvable_marker_raises_rather_than_degrading():
    """A marker lost to an unresolved annotation must not become a query.

    Compiled in a scope with no `Query` in it, which is what an SDK
    importing its markers only under ``TYPE_CHECKING`` produces.
    """
    source = (
        "from __future__ import annotations\n"
        "from typing import Annotated\n"
        "def op(self, limit: Annotated[int, Query()] = 1) -> None: ...\n"
    )
    scope: dict[str, object] = {}
    exec(compile(source, "<declared>", "exec"), scope)

    with pytest.raises(DefinitionError, match="cannot be resolved"):
        plan_for(scope["op"])


def test_an_unresolvable_annotation_is_refused_by_name():
    source = (
        "from __future__ import annotations\n"
        "from typing import Annotated\n"
        "def op(self, server_id: str, nope: NeverDefined = None) -> None: ...\n"
    )
    scope: dict[str, object] = {}
    exec(compile(source, "<declared>", "exec"), scope)

    with pytest.raises(DefinitionError, match="'nope' as 'NeverDefined'"):
        plan_for(scope["op"], "/servers/{server_id}")


# ── Time Limits ──────────────────────────────────────────────────────────────

DEEP: list = []
for _ in range(100_000):
    DEEP = [DEEP]


@pytest.mark.parametrize("value", [
    -10**5000, DEEP, [10**5000], "x" * 10_000,
], ids=["huge", "deep", "huge inside", "long"])
def test_a_refused_time_limit_is_shown_short(value):
    with pytest.raises(RequestValidationError, match="timeout=") as caught:
        RequestOptions(timeout=value)
    assert len(str(caught.value)) < 200
    with pytest.raises(ConfigurationError, match="timeout=") as caught:
        Client(HOST, timeout=value)
    assert len(str(caught.value)) < 200


class HugeIndex:
    """An index no `float` holds, of a type with no order."""

    def __index__(self) -> int:
        return 10**400


class NoFloat:
    """A number that refuses to become a `float`, of a type with no order."""

    def __float__(self) -> float:
        raise OverflowError("mine")


@pytest.mark.parametrize("name", ["timeout", "deadline"])
@pytest.mark.parametrize("value", [HugeIndex(), NoFloat()])
def test_a_time_limit_with_no_sign_to_read_is_refused(name, value):
    with pytest.raises(RequestValidationError, match=f"{name}="):
        RequestOptions(**{name: value})
    with pytest.raises(ConfigurationError, match=f"{name}="):
        Client(HOST, **{name: value})
