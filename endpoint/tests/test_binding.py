"""Covers where an argument goes, and which declarations are refused."""
from __future__ import annotations
from datetime import date
from typing import Annotated, Any

import pytest

from endpoint import (
    RequestValidationError,
    DefinitionError,
    RequestOptions,
    AsyncClient,
    Namespace,
    Resource,
    namespace,
    operation,
    resource,
    Client,
    Header,
    Query,
    Body,
    Path,
)
from endpoint.clients import CLIENT_NAMES
from endpoint.components import COMPONENT_NAMES
from endpoint.testing import MockTransport, check_operations

from library import HOST, serve


type Size    = Annotated[int, Query("pageSize")]
type Trace   = Annotated[str, Header("X-Trace")]
type Key     = Annotated[str, Path("id")]
type Payload = Annotated[dict[str, Any], Body()]
type Options = RequestOptions | None


# ── Markers ──────────────────────────────────────────────────────────────────

def test_a_marker_is_found_in_a_union_an_alias_and_both():
    class Items(Namespace[dict]):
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
    class Items(Namespace[dict]):
        @operation.get("/")
        def list(self, options: Options = None) -> dict: ...

    api = serve(Items)
    api.c.list(RequestOptions(timeout=3))
    assert api.transport.last.query == ()
    assert api.transport.last.timeout == 3


def test_a_union_of_two_markers_is_refused():
    class Items(Namespace[dict]):
        @operation.get("/")
        def list(
            self,
            size: Annotated[int, Query("a")] | Annotated[str, Query("b")],
        ) -> dict: ...

    with pytest.raises(DefinitionError, match="two parameter markers"):
        serve(Items).c.list(1)


@pytest.mark.parametrize("annotation", ["Missing", "RequestOptions.Missing"])
def test_an_annotation_that_cannot_be_resolved_is_refused(annotation):
    def find(self, ids): ...

    find.__annotations__ = {"ids": annotation, "return": "dict"}
    items = type("Items", (Namespace,), {"find": operation.get("/")(find)})
    with pytest.raises(DefinitionError, match="cannot be resolved"):
        serve(items).c.find(1)


type Broken = Missing  # noqa: F821


def test_an_alias_that_cannot_be_resolved_is_refused():
    class Items(Namespace[dict]):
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
    class Items(Namespace[dict]):
        @operation.get(path)
        def get(self, a: Any, b: Any) -> dict: ...

    Items.get.fn.__annotations__.update(
        a=Annotated[str, first], b=Annotated[str, second],
    )
    with pytest.raises(DefinitionError, match="both 'a' and 'b'"):
        serve(Items).c.get("1", "2")


# ── Arguments ────────────────────────────────────────────────────────────────

class Things(Namespace[dict]):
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


class Calendar(Namespace[dict]):
    @resource()
    def days(self) -> Days: ...

    @resource(day=DAY)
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


class Data(Resource[dict]):
    PATH = "/data/{region}"

    @operation.get("/")
    def get(self) -> dict: ...


class Root(Namespace[dict]):
    @resource(region="us")
    def data(self) -> Data: ...


def test_a_mount_does_not_replace_a_value_already_bound():
    api = serve(Root)
    with pytest.raises(DefinitionError, match="already bound"):
        api.c.bind(region="eu").data
    with pytest.raises(DefinitionError, match="already bound"):
        serve(Root, bound={"region": "eu"}).c.data
    api.c.bind(region="us").data.get()
    assert api.transport.last.path == "/data/us"


def test_an_overridden_path_no_longer_counts():
    class Old(Namespace[dict]):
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
        "HOST": HOST, "stale": namespace(old_id=1)(stale),
    })
    with pytest.raises(DefinitionError, match="old_id"):
        kind(transport=MockTransport()).stale


def test_bind_copies_a_component_with_an_init_of_its_own():
    class Counted(Namespace[dict]):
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
    class Files(Namespace[dict]):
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


# ── Mounts ───────────────────────────────────────────────────────────────────

class Entries(Resource[dict]):
    @operation.get("/")
    def get(self) -> dict: ...


class Browser(Namespace[dict]):
    @resource("/{path}", path="x")
    def inner(self) -> Entries: ...

    @resource(path="/named")
    def named(self) -> Entries: ...

    @resource()
    def plain(self) -> Entries: ...


def test_a_mount_can_fix_a_placeholder_named_path():
    api = serve(Browser)
    api.c.inner.get()
    api.c.named.get()
    api.c.plain.get()
    assert api.transport.paths() == ["/x", "/named", "/"]


class NamespaceMixin:
    @namespace()
    def browser(self) -> Browser: ...


class ResourceMixin:
    @resource()
    def entries(self) -> Entries: ...


def test_a_mixin_is_judged_by_the_class_that_inherits_it():
    class Good(NamespaceMixin, Client):
        HOST = HOST

    class Bad(ResourceMixin, Client):
        HOST = HOST

    class Below(ResourceMixin, Namespace[dict]): ...

    class Wrong(NamespaceMixin, Namespace[dict]): ...

    assert type(Good(transport=MockTransport()).browser) is Browser
    assert type(serve(Below).c.entries) is Entries
    with pytest.raises(DefinitionError, match="is a Client"):
        Bad(transport=MockTransport()).entries
    with pytest.raises(DefinitionError, match="is not a Client"):
        serve(Wrong).c.browser


# ── Refused Names And Places ─────────────────────────────────────────────────

def stub(self) -> dict: ...


@pytest.mark.parametrize("name", sorted(COMPONENT_NAMES))
def test_a_component_keeps_its_own_names(name):
    for declared in (operation.get("/")(stub), resource()(stub)):
        with pytest.raises(DefinitionError, match="Endpoint uses itself"):
            type("Items", (Namespace,), {name: declared})


@pytest.mark.parametrize("name", sorted(CLIENT_NAMES))
def test_a_client_keeps_its_own_names(name):
    with pytest.raises(DefinitionError, match="Endpoint uses itself"):
        type("Api", (Client,), {name: namespace()(stub)})


def test_the_kept_names_are_every_attribute_there_is():
    api = serve(Things)
    assert vars(api).keys() <= CLIENT_NAMES
    assert vars(api.c).keys() <= COMPONENT_NAMES


@pytest.mark.parametrize("base", [Client, AsyncClient])
def test_an_operation_on_a_client_is_refused(base):
    with pytest.raises(DefinitionError, match="declare it on a Namespace"):
        type("Api", (base,), {"ping": operation.get("/ping")(stub)})

    mixin = type("Mixin", (), {"ping": operation.get("/ping")(stub)})
    api   = type("Api", (mixin, base), {"HOST": HOST})
    built = api(transport=MockTransport() if base is Client else None)
    with pytest.raises(DefinitionError, match="declare it on a Namespace"):
        check_operations(built)
    if base is Client:
        with pytest.raises(DefinitionError, match="declare it on a Namespace"):
            built.ping()


@pytest.mark.parametrize("path", ["/{id", "/id}", "/{id-1}", "/{a}}"])
def test_a_loose_brace_is_refused(path):
    with pytest.raises(DefinitionError, match="malformed"):
        operation.get(path)(stub)
