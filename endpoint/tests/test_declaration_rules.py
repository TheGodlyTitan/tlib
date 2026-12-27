"""Covers one rule of a client's declarations at a time, with nothing sent.

The tests that use whole declarations are in `test_binding.py`,
`test_declarations.py`, `test_pages.py` and `test_client.py`.
"""
from __future__ import annotations
from inspect import Parameter
from types import SimpleNamespace
from typing import Annotated

import pytest

from endpoint import (
    RequestValidationError,
    ConfigurationError,
    DefinitionError,
    PaginationError,
    RequestOptions,
    AsyncStream,
    RetryPolicy,
    operation,
    Resource,
    Request,
    Client,
    Header,
    Path,
    mount,
)
from endpoint.binding.resolve import check_options
from endpoint.clients.base import (
    declared_codecs,
    default_headers,
    default_params,
)
from endpoint.clients.checks import check_codecs, check_retry
from endpoint.engine import accepts_any_2xx, Call
from endpoint.messages import PathTemplate
from endpoint.mounts.declared import (
    check_statics,
    close_generic,
    follow_alias,
    read_annotation,
)
from endpoint.operations.arguments import fill_values
from endpoint.operations.base import resolve_model
from endpoint.operations.pages import keep_iterators, linked_call


# ── Client settings ──────────────────────────────────────────────────────────

class Base(Client):
    HOST         = "https://a.test"
    CODECS       = {"text/a": "base", "text/b": "base"}
    HEADERS      = {"X-Lang": "en", "X-Base": "1"}
    QUERY_PARAMS = {"v": "1", "lang": "en"}


class Derived(Base):
    CODECS       = {"text/a": "derived"}
    HEADERS      = {"x-lang": "fr"}
    QUERY_PARAMS = {"v": "2"}


def test_a_subclass_declares_over_its_base_and_the_caller_over_both():
    assert declared_codecs(Derived) == {"text/a": "derived", "text/b": "base"}
    assert dict(default_params(Derived, {"v": "3"})) == {"v": "3", "lang": "en"}
    assert dict(default_params(Derived, {})) == {"v": "2", "lang": "en"}
    assert default_headers(Derived, {}) == {"x-lang": "fr", "X-Base": "1"}
    assert default_headers(Derived, {"X-LANG": "de"}) == {
        "X-LANG": "de", "X-Base": "1",
    }


@pytest.mark.parametrize("keys, plainest", [
    (("text/a", " Text/A ", "text/a; q=1"), "text/a"),
    (("text/a; q=1", " Text/A ", "text/a"), "text/a"),
    ((" Text/A ", "text/a; q=1"), " Text/A "),
])
def test_the_plainest_spelling_of_a_media_type_wins(keys, plainest):
    kind = type("Spelled", (Client,), {"CODECS": {key: key for key in keys}})
    assert declared_codecs(kind) == {"text/a": plainest}


def test_a_default_parameter_with_no_text_is_a_configuration_error():
    with pytest.raises(ConfigurationError, match="params= or QUERY_PARAMS"):
        default_params(Base, {"v": object()})


@pytest.mark.parametrize("codec", [
    None,
    SimpleNamespace(decode=len),
    SimpleNamespace(encode=len),
])
def test_a_codec_needs_one_direction_only(codec):
    check_codecs({"text/a": codec})


@pytest.mark.parametrize("codec", [object(), "utf-8", b"utf-8", dict])
def test_what_neither_reads_nor_writes_is_no_codec(codec):
    with pytest.raises(ConfigurationError, match=r"CODECS\['text/a'\]"):
        check_codecs({"text/a": codec})


def test_a_retry_policy_has_its_methods_and_a_budget():
    check_retry(None)
    check_retry(RetryPolicy())
    methods = {"next_delay": len, "should_retry_error": len}
    check_retry(SimpleNamespace(**methods, budget=None))
    with pytest.raises(ConfigurationError, match="has no budget"):
        check_retry(SimpleNamespace(**methods))
    with pytest.raises(ConfigurationError, match="should_retry_error"):
        check_retry(SimpleNamespace(next_delay=len, budget=None))


# ── Arguments ────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("default", [None, ..., RequestOptions()])
def test_request_options_may_default_to_nothing_set(default):
    check_options("Api.get", "options", default, None)


@pytest.mark.parametrize("default, earlier, message", [
    (Parameter.empty, None, "requires 'options'"),
    (RequestOptions(timeout=1), None, "never applied"),
    (None, "first", "twice, as 'first' and 'options'"),
    # The first rule broken is the one named.
    (Parameter.empty, "first", "requires 'options'"),
])
def test_request_options_that_cannot_be_used_are_refused(
    default, earlier, message,
):
    with pytest.raises(DefinitionError, match=message):
        check_options("Api.get", "options", default, earlier)


class Shelf(Resource[dict]):
    PATH  = "/shelves"
    MODEL = list

    @operation.get("/{shelf}/{book}")
    def get(
        self,
        shelf: Annotated[object, Path(encoder="s-{}".format)],
        book:  object,
        tags:  object = None,
        etag:  Annotated[object, Header("ETag", encoder=",".join)] = None,
    ) -> dict: ...

    @operation.get("/")
    def undeclared(self): ...

    @operation.get("/events")
    def events(self) -> AsyncStream: ...


class Untyped(Resource):
    PATH = "/untyped"

    @operation.get("/")
    def get(self): ...


class Api(Client):
    HOST = "https://a.test"

    @mount()
    def shelves(self) -> Shelf: ...

    @mount()
    def untyped(self) -> Untyped: ...


@pytest.fixture
def api():
    with Api() as client:
        yield client


@pytest.fixture
def binding(api):
    return Shelf.get.plan_for(api.shelves).binding


def test_a_path_value_is_the_supplied_one_encoded_or_the_bound_one(binding):
    bound = {"shelf": 1, "other": 9}
    given = {"book": 2}
    assert fill_values(binding.path, given, bound, ()) == {
        "shelf": "s-1", "book": 2, "other": 9,
    }
    assert bound == {"shelf": 1, "other": 9}
    given = {"book": 2, "shelf": 3}
    assert fill_values(binding.path, given, bound, ())["shelf"] == "s-3"


def test_only_a_fixed_value_refuses_another(binding):
    bound = {"shelf": 1}
    same  = {"book": 2, "shelf": 1}
    assert fill_values(binding.path, same, bound, {"shelf"})["shelf"] == "s-1"
    with pytest.raises(RequestValidationError, match="shelf"):
        fill_values(binding.path, {**same, "shelf": 3}, bound, {"shelf"})


def test_an_iterator_is_kept_for_every_page_of_a_walk(binding):
    given = {
        "shelf": 1, "book": 2, "tags": iter("ab"), "etag": iter("cd"),
    }
    sent  = keep_iterators(binding, given)
    assert sent["tags"] == ["a", "b"]
    assert sent["shelf"] == 1
    # As a generator, which can tell that an encoder read it to its end.
    assert sent["etag"].gi_frame is not None
    assert [*sent["etag"]] == ["c", "d"]
    assert sent["etag"].gi_frame is None
    assert given["tags"] is not sent["tags"]


# ── Pages ────────────────────────────────────────────────────────────────────

def make_calls():
    """Return a walk's first call, and one a redirect took elsewhere."""
    request = Request("GET", "https://a.test/v1/x", headers={"Key": "k"})
    first   = Call(request, accepts_any_2xx)
    later   = Call(request, accepts_any_2xx, reached=["https://a.test/v2/x"])
    return first, later


def test_a_link_is_relative_to_the_url_that_answered():
    first, later = make_calls()
    call = linked_call(Shelf.get, later, first, "y?page=2", "Key")
    assert call.request.url == "https://a.test/v2/y?page=2"
    assert "Key" not in call.request.headers


def test_a_link_that_is_no_url_names_the_operation_alone():
    first, later = make_calls()
    with pytest.raises(PaginationError, match="Shelf.get") as caught:
        linked_call(Shelf.get, later, first, "http://[secret", None)
    assert "secret" not in str(caught.value)
    assert caught.value.__cause__ is None


# ── Response models ──────────────────────────────────────────────────────────

def test_a_response_model_is_the_declared_one_or_the_components(api):
    assert resolve_model(Shelf.get, api.shelves) is dict
    assert resolve_model(Shelf.undeclared, api.shelves) is list


def test_a_response_model_that_cannot_be_built_here_is_refused(api):
    with pytest.raises(DefinitionError, match="no response model"):
        resolve_model(Untyped.get, api.untyped)
    with pytest.raises(DefinitionError, match="AsyncStream.*use Stream"):
        resolve_model(Shelf.events, api.shelves)


# ── Mounts ───────────────────────────────────────────────────────────────────

class Listing[ItemT](Resource[ItemT]):
    PATH = "/listing"


type Plain     = Shelf
type Twice     = Plain
type Loop      = Loop
type Lost      = Missing  # noqa: F821
type Of[ItemT] = Listing[ItemT]


@pytest.mark.parametrize("annotation, expected", [
    (Shelf, Shelf), (Plain, Shelf), (Twice, Shelf), (Loop, Loop), (Of, Of),
])
def test_an_alias_is_followed_to_what_it_names(annotation, expected):
    assert follow_alias(annotation, "shelves") is expected


def test_an_alias_that_cannot_be_read_names_its_mount():
    with pytest.raises(DefinitionError, match="'shelves'.*Missing"):
        follow_alias(Lost, "shelves")


def test_a_generic_component_is_closed_only_with_its_arguments():
    closed = close_generic(Listing, Listing[int], "listing")
    assert issubclass(closed, Listing)
    assert closed is not Listing
    (open_item,) = Listing.__type_params__
    with pytest.raises(DefinitionError, match="ItemT left open"):
        close_generic(Listing, Listing[open_item], "listing")


def test_a_mount_is_read_from_its_return_annotation():
    def found(self) -> Shelf: ...
    def bare(self): ...
    def lost(self) -> Missing: ...  # noqa: F821

    assert read_annotation(mount()(found)) is Shelf
    with pytest.raises(DefinitionError, match="no return annotation"):
        read_annotation(mount()(bare))
    with pytest.raises(DefinitionError, match="cannot be resolved"):
        read_annotation(mount()(lost))


@pytest.mark.parametrize("statics, bound, message", [
    ({"region": "eu"}, {}, None),
    ({"region": "eu"}, {"region": "eu"}, None),
    ({"shelf": 1}, {"shelf": "1"}, None),
    ({"shelf": 1}, {}, None),
    ({"other": 1}, {}, "no path beneath it names"),
    ({"region": "eu"}, {"region": "us"}, "already bound"),
    ({"region": "eu"}, {"region": object()}, "already bound"),
])
def test_a_fixed_value_fills_a_path_and_agrees_with_any_above(
    statics, bound, message,
):
    def shelves(self) -> Shelf: ...
    declared = mount("/{region}", **statics)(shelves)
    prefix   = PathTemplate.parse("/{region}")
    if message is None:
        check_statics(declared, Shelf, prefix, bound)
        return
    with pytest.raises(DefinitionError, match=message):
        check_statics(declared, Shelf, prefix, bound)
