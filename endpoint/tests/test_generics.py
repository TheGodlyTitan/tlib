"""Covers operations that return a component's type parameter.

Annotations here are evaluated as the module is read, and the same
classes are built again from text annotations, since the two reach the
framework in different forms.
"""
import asyncio
from collections.abc import Sequence
from dataclasses import dataclass
from functools import partial, wraps
from pathlib import Path
from types import ModuleType
from typing import Annotated, Any, Generic, Literal, TypedDict, TypeVar
import sys

import msgspec
import pydantic
import pytest
import typing_extensions

from endpoint import (
    AdapterRegistry,
    AsyncClient,
    AsyncResource,
    Body,
    Client,
    DefinitionError,
    MsgspecAdapter,
    Resource,
    ResponseValidationError,
    mount,
    operation,
    PydanticAdapter,
    QueryStyle,
    Result,
    StdlibAdapter,
    type_argument,
)
from endpoint.binding import type_hints
from endpoint.testing import AsyncMockTransport, MockTransport, Route


ItemT = TypeVar("ItemT")
KeyT  = TypeVar("KeyT")


@dataclass
class Plain:
    id: int


class Struct(msgspec.Struct):
    id: int


class Model(pydantic.BaseModel):
    id: int


@dataclass
class PlainPage[T]:
    data: list[T]


class StructPage(msgspec.Struct, Generic[ItemT]):
    # msgspec 0.18 cannot read a bracketed parameter from text.
    data: list[ItemT]


class ModelPage[T](pydantic.BaseModel):
    data: list[T]


type Several[T] = list[T]


class Records[RecordT, NewT](Resource[RecordT]):
    @operation("GET", "/{key}")
    def retrieve(self, key: int) -> RecordT: ...

    @operation("GET", "/")
    def all(self) -> list[RecordT]: ...

    @operation("GET", "/")
    def several(self) -> Several[RecordT]: ...

    @operation("GET", "/")
    def sequence(self) -> Annotated[Sequence[RecordT], "note"]: ...

    @operation("GET", "/{key}")
    def with_response(self, key: int) -> Result[RecordT]: ...

    @operation("GET", "/{key}")
    def optional(self, key: int) -> RecordT | None: ...

    @operation("GET", "/")
    def maybe_all(self) -> list[RecordT] | None: ...

    @operation("GET", "/{key}", response=RecordT)
    def named(self, key: int) -> Any: ...

    @operation("POST", "/", status=201)
    def create(self, new: Annotated[NewT, Body()]) -> RecordT: ...

    @operation("GET", "/page")
    def plain_page(self) -> PlainPage[RecordT]: ...

    @operation("GET", "/page")
    def struct_page(self) -> StructPage[RecordT]: ...

    @operation("GET", "/page")
    def model_page(self) -> ModelPage[RecordT]: ...


class Middle[T](Records[T, dict[str, Any]]):
    """Passes its own parameter on, and fixes the other."""


class Plains(Middle[Plain]):
    PATH = "/records"


class Structs(Middle[Struct]):
    PATH = "/records"


class Models(Middle[Model]):
    PATH = "/records"


class Lists(Records[list[Plain], Plain]):
    """Fills the parameter with a type that has arguments of its own."""

    PATH = "/lists"


class Older(Resource[ItemT], Generic[ItemT, KeyT]):
    @operation("GET", "/{key}")
    def retrieve(self, key: int) -> ItemT: ...


class Swapped(Older[KeyT, ItemT], Generic[ItemT, KeyT]):
    """Reuses both variables in the other order."""


class Olds(Swapped[str, Plain]):
    PATH = "/records"


class Named(Records):
    """Names no argument for either parameter."""

    PATH = "/records"


class Api(Client):
    HOST = "https://api.test"

    @mount()
    def plains(self) -> Plains: ...

    @mount()
    def structs(self) -> Structs: ...

    @mount()
    def models(self) -> Models: ...

    @mount()
    def lists(self) -> Lists: ...

    @mount()
    def olds(self) -> Olds: ...

    @mount()
    def named(self) -> Named: ...


class AsyncRecords[RecordT](AsyncResource[RecordT]):
    @operation("GET", "/{key}")
    async def retrieve(self, key: int) -> RecordT: ...


class AsyncPlains(AsyncRecords[Plain]):
    PATH = "/records"


class AsyncApi(AsyncClient):
    HOST = "https://api.test"

    @mount()
    def plains(self) -> AsyncPlains: ...


# ── Both Annotation Forms ────────────────────────────────────────────────────

ABOVE   = Path(__file__).read_text(encoding="utf-8").partition("# ── Both")[0]
SOURCE  = "from __future__ import annotations\n" + ABOVE.partition('"""\n')[2]
TEXTUAL = ModuleType("textual_generics")
sys.modules[TEXTUAL.__name__] = TEXTUAL
exec(compile(SOURCE, TEXTUAL.__name__, "exec"), TEXTUAL.__dict__)

ONE    = {"id": 1}
ROUTES = [
    Route.json("GET", "/records/1", ONE),
    Route.json("GET", "/records", [ONE]),
    Route.json("GET", "/records/page", {"data": [ONE]}),
    Route.json("POST", "/records", ONE, 201),
    Route.json("GET", "/lists/1", [ONE]),
]


@pytest.fixture(params=["evaluated", "text"])
def module(request):
    return globals() if request.param == "evaluated" else TEXTUAL.__dict__


def build(module, adapter=StdlibAdapter):
    return module["Api"](transport=MockTransport(ROUTES), adapter=adapter())


# ── Resolving ────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("mount, model, page, adapter", [
    ("plains", "Plain", "plain_page", StdlibAdapter),
    ("structs", "Struct", "struct_page", MsgspecAdapter),
    ("models", "Model", "model_page", PydanticAdapter),
])
def test_a_type_parameter_becomes_the_subclasss_model(
    module, mount, model, page, adapter,
):
    records = getattr(build(module, adapter), mount)
    kind    = module[model]
    assert type(records.retrieve(1))            is kind
    assert type(records.optional(1))            is kind
    assert type(records.maybe_all()[0])         is kind
    assert type(records.named(1))               is kind
    assert type(records.with_response(1).value) is kind
    assert type(records.create({"id": 1}))      is kind
    assert type(getattr(records, page)().data[0]) is kind
    for listing in (records.all, records.sequence):
        assert type(listing()[0]) is kind


def test_an_alias_naming_a_parameter_is_built_through_it(module):
    # Pydantic 2.4 and msgspec 0.18 do not read a generic alias at all.
    [found] = build(module).plains.several()
    assert type(found) is module["Plain"]


def test_a_parameter_filled_with_a_container_is_built_through_it(module):
    [found] = build(module).lists.retrieve(1)
    assert type(found) is module["Plain"]


def test_a_reused_variable_is_followed_through_each_base(module):
    assert type(build(module).olds.retrieve(1)) is module["Plain"]


def test_an_awaited_operation_resolves_too(module):
    api = module["AsyncApi"](transport=AsyncMockTransport(ROUTES))
    assert type(asyncio.run(api.plains.retrieve(1))) is module["Plain"]


def test_one_base_answers_in_a_different_model_per_subclass(module):
    api = build(module)
    assert type(api.plains.retrieve(1))   is module["Plain"]
    assert type(api.lists.retrieve(1)[0]) is module["Plain"]
    assert isinstance(api.lists.retrieve(1), list)


# ── Refusing ─────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("name, args", [
    ("retrieve", (1,)), ("all", ()), ("with_response", (1,)),
    ("optional", (1,)), ("named", (1,)), ("plain_page", ()),
    ("struct_page", ()), ("model_page", ()),
])
def test_an_unfilled_parameter_is_refused_before_sending(module, name, args):
    api = build(module)
    with pytest.raises(DefinitionError, match=r"RecordT.*Named"):
        getattr(api.named, name)(*args)
    assert not api.transport.calls


def test_a_functions_own_parameter_is_refused():
    class Loose(Resource[Any]):
        @operation("GET", "/")
        def go[T](self) -> list[T]: ...

    class Own(Client):
        HOST = "https://api.test"

        @mount()
        def loose(self) -> Loose: ...

    with pytest.raises(DefinitionError, match="returns T"):
        Own(transport=MockTransport()).loose.go()


def test_a_bare_generic_model_still_leaves_its_own_items_open():
    class Bare(Resource[Any]):
        PATH = "/records/page"

        @operation("GET", "/")
        def go(self) -> PlainPage: ...

    class Own(Client):
        HOST = "https://api.test"

        @mount()
        def bare(self) -> Bare: ...

    assert Own(transport=MockTransport(ROUTES)).bare.go().data == [ONE]


# ── Mounting With Arguments ──────────────────────────────────────────────────

class Listing[PageT](Resource[PageT]):
    PATH = "/records"

    @operation("GET", "/")
    def all(self) -> list[PageT]: ...

    @operation("GET", "/{key}")
    def retrieve(self, key: int) -> PageT: ...


class Passing[PageT](Resource[PageT]):
    @mount()
    def beneath(self) -> Listing[PageT]: ...


class Mounts(Resource[Any]):
    @mount()
    def plains(self) -> Listing[Plain]: ...

    @mount(path="/lists")
    def lists(self) -> Listing[list[Plain]]: ...


class AsyncMounts(AsyncClient):
    HOST = "https://api.test"

    @mount(path="/records")
    def plains(self) -> AsyncRecords[Plain]: ...


class Mounted(Client):
    HOST = "https://api.test"

    @mount()
    def mounts(self) -> Mounts: ...

    @mount()
    def passing(self) -> Passing[Plain]: ...


def test_a_mount_may_name_the_argument_itself():
    api = Mounted(transport=MockTransport(ROUTES))
    assert type(api.mounts.plains.retrieve(1))   is Plain
    assert type(api.mounts.plains.all()[0])      is Plain
    assert type(api.mounts.lists.retrieve(1)[0]) is Plain
    assert isinstance(api.mounts.plains, Listing)
    assert repr(api.mounts.plains) == "<Listing /records ready>"
    assert api.mounts.plains.bind(key=1).bound == {"key": 1}


def test_an_awaited_component_may_be_mounted_with_its_argument():
    api = AsyncMounts(transport=AsyncMockTransport(ROUTES))
    assert type(asyncio.run(api.plains.retrieve(1))) is Plain


def test_a_mount_that_leaves_an_argument_open_is_refused():
    api = Mounted(transport=MockTransport(ROUTES))
    with pytest.raises(DefinitionError, match="Listing with PageT left open"):
        api.passing.beneath


def test_a_mounted_type_that_is_no_component_is_still_refused():
    class Wrong(Client):
        HOST = "https://api.test"

        @mount()
        def wrong(self) -> list[Plain]: ...

    with pytest.raises(DefinitionError, match="not a Resource or AsyncResource"):
        Wrong(transport=MockTransport()).wrong


# ── Defaults Naming A Parameter ──────────────────────────────────────────────

# From typing_extensions, since Python 3.12 cannot write ``[B = A]``.
EchoT  = typing_extensions.TypeVar("EchoT", default=ItemT)
AgainT = typing_extensions.TypeVar("AgainT", default=EchoT)
ManyT  = typing_extensions.TypeVar("ManyT", default=list[EchoT])
LostT  = typing_extensions.TypeVar("LostT", default="Nowhere")  # noqa: F821
SetT   = typing_extensions.TypeVar("SetT", default=int)


class Held(Generic[ItemT]): ...


class Echo(Held[EchoT], Generic[ItemT, EchoT]): ...


class Again(Held[AgainT], Generic[ItemT, EchoT, AgainT]): ...


class Many(Held[ManyT], Generic[ItemT, EchoT, ManyT]): ...


class Lost(Held[LostT], Generic[ItemT, LostT]): ...


@pytest.mark.parametrize("value, filled", [
    (Echo[int](), int),
    (Echo[int, str](), str),
    (Again[int](), int),
    (Again[int, str](), str),
    (Many[int](), list[int]),
    (Many[int, str](), list[str]),
])
def test_a_default_naming_a_parameter_fills_a_type_argument(value, filled):
    assert type_argument(value, Held) == filled


@pytest.mark.parametrize("value", [
    Echo(), Again(), Many(), Echo[KeyT](), Again[int, KeyT](),
])
def test_a_default_naming_what_nothing_fills_is_no_type_argument(value):
    with pytest.raises(DefinitionError, match="does not say what fills"):
        type_argument(value, Held)


def test_a_default_that_names_nothing_is_said_to():
    with pytest.raises(DefinitionError, match="Nowhere"):
        type_argument(Lost[int](), Held)


class Echoes(Resource[Any], Generic[ItemT, EchoT, AgainT]):
    PATH = "/records"

    @operation("GET", "/1")
    def first(self) -> ItemT: ...

    @operation("GET", "/1")
    def second(self) -> EchoT: ...

    @operation("GET", "/1")
    def third(self) -> AgainT: ...


class AsyncEchoes(AsyncResource[Any], Generic[ItemT, EchoT]):
    PATH = "/records"

    @operation("GET", "/1")
    async def second(self) -> EchoT: ...


class Spread[PageT, *Ts](Resource[Any]):
    PATH = "/records"

    @operation("GET", "/1")
    def first(self) -> PageT: ...


class Unread(Resource[Any], Generic[ItemT, LostT]):
    PATH = "/records"

    @operation("GET", "/1")
    def first(self) -> ItemT: ...


class Between(Resource[Any], Generic[ItemT, LostT, SetT]):
    PATH = "/records"

    @operation("GET", "/1")
    def first(self) -> ItemT: ...


class EchoUnread(Resource[Any], Generic[ItemT, EchoT, LostT]):
    PATH = "/records"

    @operation("GET", "/1")
    def second(self) -> EchoT: ...


def mounting(component: Any) -> Client:
    """Return a client whose `kept` mounts `component`."""
    def held(self): ...

    held.__annotations__ = {"return": component}

    class Own(Client):
        HOST = "https://api.test"
        kept = mount()(held)

    return Own(transport=MockTransport(ROUTES))


@pytest.mark.parametrize("component, kinds", [
    (Echoes[Plain],              (Plain, Plain, Plain)),
    (Echoes[Plain, dict],        (Plain, dict, dict)),
    (Echoes[Plain, dict, Plain], (Plain, dict, Plain)),
])
def test_a_mount_fills_a_default_naming_a_parameter(component, kinds):
    kept  = mounting(component).kept
    found = (kept.first(), kept.second(), kept.third())
    assert tuple(map(type, found)) == kinds


def test_an_awaited_mount_fills_a_default_naming_a_parameter():
    class Own(AsyncClient):
        HOST = "https://api.test"

        @mount()
        def kept(self) -> AsyncEchoes[Plain]: ...

    api = Own(transport=AsyncMockTransport(ROUTES))
    assert type(asyncio.run(api.kept.second())) is Plain


@pytest.mark.parametrize("component", [
    Spread[Plain],
    Spread[Plain, int, str],
    Unread[Plain],
    Between[Plain],
])
def test_a_mount_keeps_the_arguments_no_default_fills(component):
    kept = mounting(component).kept
    assert type(kept).__orig_bases__ == (component,)
    assert type(kept.first()) is Plain


def test_a_default_no_operation_uses_may_name_nothing():
    kept = mounting(EchoUnread[Plain]).kept
    assert type(kept.second()) is Plain


@pytest.mark.parametrize("component, left", [
    (Older[Plain, ItemT],         "ItemT"),
    (Echoes[Plain, list[ItemT]],  "ItemT"),
    (Echoes[KeyT],                "KeyT"),
])
def test_a_variable_two_classes_share_is_still_left_open(component, left):
    """An outer class's open `ItemT` is not the mounted class's own."""
    with pytest.raises(DefinitionError, match=f"with {left} left open"):
        mounting(component).kept


class Paired[ItemT, PageT](Resource[Any]):
    PATH = "/records"

    def __class_getitem__(cls, item):
        return super().__class_getitem__((item, dict))

    @operation("GET", "/1")
    def first(self) -> ItemT: ...

    @operation("GET", "/1")
    def second(self) -> PageT: ...


class AsyncPaired[ItemT, PageT](AsyncResource[Any]):
    PATH = "/records"

    def __class_getitem__(cls, item):
        return super().__class_getitem__((item, dict))

    @operation("GET", "/1")
    async def first(self) -> ItemT: ...


def test_a_component_that_fills_its_own_arguments_is_asked_once():
    kept = mounting(Paired[Plain]).kept
    assert (type(kept.first()), type(kept.second())) == (Plain, dict)


def test_an_awaited_component_that_fills_its_own_arguments_is_asked_once():
    class Own(AsyncClient):
        HOST = "https://api.test"

        @mount()
        def kept(self) -> AsyncPaired[Plain]: ...

    api = Own(transport=AsyncMockTransport(ROUTES))
    assert type(asyncio.run(api.kept.first())) is Plain


# ── Generic Aliases ──────────────────────────────────────────────────────────

type Keyed[K, V] = dict[V, list[K]]


def test_a_generic_alias_keeps_its_arguments():
    [found] = StdlibAdapter().convert([ONE], Several[Plain])
    assert type(found) is Plain
    built = StdlibAdapter().convert({"a": [ONE]}, Keyed[Plain, str])
    assert type(built["a"][0]) is Plain


class Aliased[T](Resource[T]):
    PATH = "/records"

    type Items  = list[T]
    type More   = Items
    type One    = T
    type Tree   = T | list[Tree]
    type Either = PlainPage[T] | ModelPage[T]

    @operation("GET", "/")
    def items(self) -> Items: ...

    @operation("GET", "/")
    def more(self) -> More: ...

    @operation("GET", "/")
    def maybe(self) -> Items | None: ...

    @operation("GET", "/1")
    def one(self) -> One: ...

    @operation("GET", "/1")
    def tree(self) -> Tree: ...

    @operation("GET", "/nested")
    def nested(self) -> list[Items]: ...

    @operation("GET", "/nested")
    def nested_tree(self) -> Tree: ...

    @operation("GET", "/page")
    def either(self) -> Either: ...


class AliasedPlains(Aliased[Plain]):
    pass


class AliasedBeneath[T](Resource[T]):
    type Items = list[T]

    @mount()
    def beneath(self) -> Listing[Items]: ...


class Aliases(Client):
    HOST = "https://api.test"

    @mount()
    def named(self) -> Aliased[Plain]: ...

    @mount()
    def subclassed(self) -> AliasedPlains: ...

    @mount()
    def structs(self) -> Aliased[Struct]: ...

    @mount()
    def unfilled(self) -> Aliased: ...

    @mount()
    def passing(self) -> AliasedBeneath[Plain]: ...


NESTED = Route.json("GET", "/records/nested", [[ONE]])


@pytest.mark.parametrize("name", ["named", "subclassed"])
def test_an_alias_in_a_generic_component_names_its_parameter(name):
    api     = Aliases(transport=MockTransport([*ROUTES, NESTED]))
    records = getattr(api, name)
    for operated in (records.items, records.more, records.maybe):
        assert operated() == [Plain(1)]
    assert records.one() == records.tree() == Plain(1)
    assert records.nested() == [[Plain(1)]]


@pytest.mark.parametrize("name, adapter", [
    ("named", StdlibAdapter),
    pytest.param("structs", MsgspecAdapter, marks=pytest.mark.skipif(
        msgspec.__version__.startswith("0.18"),
        reason="msgspec 0.18 does not read a type alias",
    )),
])
def test_a_recursive_alias_still_answers_below_its_first_level(name, adapter):
    api = Aliases(transport=MockTransport([NESTED]), adapter=adapter())
    assert getattr(api, name).nested_tree() == [[ONE]]


@pytest.mark.skipif(
    sys.version_info < (3, 13), reason="Python 3.13 added parameter defaults",
)
def test_a_recursive_alias_is_not_opened_again_for_a_default():
    Default = TypeVar("Default", default=int)

    class Open(Aliased[Plain], Generic[Default]):
        pass

    class Api(Client):
        HOST = "https://api.test"

        @mount()
        def open(self) -> Open: ...

    assert Api(transport=MockTransport(ROUTES)).open.tree() == Plain(1)


def test_a_mount_whose_alias_leaves_an_argument_open_is_refused():
    api = Aliases(transport=MockTransport(ROUTES))
    with pytest.raises(DefinitionError, match="Listing with T left open"):
        api.passing.beneath


@pytest.mark.parametrize("name", [
    "items", "more", "maybe", "one", "tree", "nested", "nested_tree", "either",
])
def test_an_alias_naming_an_unfilled_parameter_is_refused(name):
    api = Aliases(transport=MockTransport([*ROUTES, NESTED]))
    with pytest.raises(DefinitionError, match="returns T, which Aliased"):
        getattr(api.unfilled, name)()
    assert not api.transport.calls


@dataclass
class AliasedPage[T]:
    type Rows = list[T]
    type Tree = T | list[Tree]
    rows: Rows
    tree: Tree


class AliasedDict[T](TypedDict):
    type Rows = list[T]
    type Tree = T | list[Tree]
    rows: Rows
    tree: Tree


class PlainAliasedPage(AliasedPage[Plain]): ...


class PlainAliasedDict(AliasedDict[Plain]): ...


@pytest.mark.parametrize("model", [
    AliasedPage[Plain], PlainAliasedPage, AliasedDict[Plain], PlainAliasedDict,
])
def test_an_aliased_field_names_its_classs_parameter(model):
    built = StdlibAdapter().convert({"rows": [ONE], "tree": ONE}, model)
    read  = dict.get if isinstance(built, dict) else getattr
    found = {name: read(built, name) for name in ("rows", "tree")}
    assert found == {"rows": [Plain(1)], "tree": Plain(1)}


def test_an_aliased_field_nothing_fills_is_untyped():
    built = StdlibAdapter().convert({"rows": [ONE], "tree": [ONE]}, AliasedPage)
    assert built == AliasedPage(rows=[ONE], tree=[ONE])


def test_the_registry_reads_a_library_through_a_generic_alias():
    chosen = AdapterRegistry().adapter_for(Several[Model])
    assert isinstance(chosen, PydanticAdapter)


def test_an_unresolvable_name_does_not_blame_a_marker_that_resolves():
    source = ModuleType("one_bad_name")
    exec(
        "from __future__ import annotations\n"
        "from typing import Annotated\n"
        "from endpoint import Body\n"
        "def go(self, new: Annotated[int, Body()]) -> Missing: ...\n",
        source.__dict__,
    )
    hints = type_hints(source.go)
    assert set(hints) == {"new"}


class Choosing[KindT](Resource[KindT]):
    @operation("GET", "/records/1")
    def pick(self) -> Annotated[KindT | Literal["none"], "a note"]: ...

    @operation("GET", "/records")
    def capped(self) -> Annotated[list[KindT], msgspec.Meta(max_length=0)]: ...


class Chosen(Choosing[Plain]):
    pass


class Choices(Client):
    HOST = "https://api.test"

    @mount()
    def chosen(self) -> Chosen: ...


def test_a_parameter_beside_a_literal_is_filled():
    api = Choices(transport=MockTransport(ROUTES))
    assert type(api.chosen.pick()) is Plain


def test_a_filled_annotation_keeps_its_constraints():
    api = Choices(transport=MockTransport(ROUTES), adapter=MsgspecAdapter())
    with pytest.raises(ResponseValidationError):
        api.chosen.capped()


@pytest.mark.skipif(
    sys.version_info < (3, 13), reason="Python 3.13 added parameter defaults",
)
def test_a_parameter_nothing_fills_uses_its_default():
    Default = TypeVar("Default", default=Plain)

    class Open(Resource[Default], Generic[Default]):
        @operation("GET", "/records/1")
        def one(self) -> Default: ...

    class Settled(Open):
        pass

    class Api(Client):
        HOST = "https://api.test"

        @mount()
        def settled(self) -> Settled: ...

    assert type(Api(transport=MockTransport(ROUTES)).settled.one()) is Plain


def wrapped(source: str, future: bool = True) -> tuple[ModuleType, ModuleType]:
    """Return a decorator's module, and one whose `source` uses it.

    ``wrap`` only wraps, and ``mark`` annotates `g` with its own `Theirs`.
    """
    wrapper = ModuleType("wrapper")
    exec(
        "import functools\n"
        "class Theirs: pass\n"
        "class Local: pass\n"
        "def wrap(fn):\n"
        "    @functools.wraps(fn)\n"
        "    def inner(*args): return fn(*args)\n"
        "    return inner\n"
        "def mark(annotation):\n"
        "    def marked(fn):\n"
        "        inner = wrap(fn)\n"
        "        given = {**inner.__annotations__, 'g': annotation}\n"
        "        inner.__annotations__ = given\n"
        "        return inner\n"
        "    return marked\n",
        wrapper.__dict__,
    )
    module = ModuleType("wrapped")
    vars(module).update(wrap=wrapper.wrap, mark=wrapper.mark)
    code = compile(
        "from __future__ import annotations\n" * future + source,
        "wrapped", "exec", dont_inherit=True,
    )
    exec(code, module.__dict__)
    return wrapper, module


@pytest.mark.parametrize("future", [True, False])
@pytest.mark.parametrize("written, kind", [
    ("Theirs",       lambda theirs: theirs),
    (list["Theirs"], lambda theirs: list[theirs]),  # noqa: F821
], ids=["text", "nested"])
def test_a_wrapped_declaration_is_read_in_its_own_module(
    written, kind, future,
):
    wrapper, source = wrapped(
        "class Local: pass\n"
        "def declare(written):\n"
        "    @mark(written)\n"
        "    def go(self, f: Local, g: int) -> 'Missing': ...\n"
        "    return go\n",
        future,
    )
    assert type_hints(source.declare(written)) == {
        "f": source.Local, "g": kind(wrapper.Theirs),
    }


@pytest.mark.parametrize("written", ["Theirs", "'Theirs'", "list['Theirs']"])
@pytest.mark.parametrize("future", [True, False])
def test_a_decorators_module_gives_a_function_no_name(written, future):
    if sys.version_info < (3, 14) and not future and written == "Theirs":
        pytest.skip("evaluated at once")
    _, source = wrapped(
        "@wrap\n"
        f"def takes(self, g: {written}): ...\n"
        "@wrap\n"
        f"def gives(self) -> {written}: ...\n",
        future,
    )
    with pytest.raises(DefinitionError, match="annotates 'g'"):
        type_hints(source.takes)
    assert type_hints(source.gives) == {}


def test_a_decorator_may_wrap_what_has_no_annotations():
    @wraps(partial(print))
    def go(self, f: int) -> "Missing": ...  # noqa: F821

    assert type_hints(go) == {"f": int}


def test_a_class_in_the_body_wins_over_a_decorators():
    _, source = wrapped(
        "class Books:\n"
        "    class Local: pass\n"
        "    @wrap\n"
        "    def go(self, f: Local) -> Local: ...\n",
    )
    books = source.Books
    assert type_hints(books.go, books) == {
        "f": books.Local, "return": books.Local,
    }


def test_an_operations_own_type_parameter_survives_another_failure():
    source = ModuleType("own_parameter")
    exec(
        "from __future__ import annotations\n"
        "M = int\n"
        "def go[M](self, x: list[M]) -> Missing: ...\n",
        source.__dict__,
    )
    [parameter] = source.go.__type_params__
    assert type_hints(source.go) == {"x": list[parameter]}


def test_a_class_in_the_body_fills_only_a_name_the_module_lacks():
    source = ModuleType("nested_class")
    exec(
        "from __future__ import annotations\n"
        "class Local: pass\n"
        "class Books:\n"
        "    class Local: pass\n"
        "    class Filter: pass\n"
        "    def go(self, f: Filter, g: Local) -> Missing: ...\n",
        source.__dict__,
    )
    books = source.Books
    assert type_hints(books.go, books) == {
        "f": books.Filter, "g": source.Local,
    }


def test_an_alias_in_the_body_is_read():
    source = ModuleType("nested_alias")
    exec(
        "from __future__ import annotations\n"
        "class Books:\n"
        "    type Kind = str\n"
        "    Ids = list[int]\n"
        "    def go(self, k: Kind, i: Ids) -> Missing: ...\n",
        source.__dict__,
    )
    books = source.Books
    assert type_hints(books.go, books) == {"k": books.Kind, "i": list[int]}


@pytest.mark.parametrize("returned", ["int", "Missing"])
def test_a_marker_is_read_in_the_class_body(returned):
    """Whether or not another annotation can be resolved."""
    source = ModuleType("body_marker")
    exec(
        "from __future__ import annotations\n"
        "from datetime import date\n"
        "from typing import Annotated\n"
        "from endpoint import Query, QueryStyle\n"
        "def shout(value): ...\n"
        "class Books:\n"
        "    STYLE = QueryStyle.COMMA\n"
        "    def format(value): ...\n"
        "    def shout(value): ...\n"
        "    def date(self): ...\n"
        "    def list(self): ...\n"
        "    def go(\n"
        "        self,\n"
        "        a: Annotated[str, Query(encoder=format)],\n"
        "        b: Annotated[str, Query(encoder=shout)],\n"
        "        c: Annotated[str, Query(style=STYLE)],\n"
        "        d: date | None,\n"
        "        e: list[int],\n"
        f"    ) -> {returned}: ...\n",
        source.__dict__,
    )
    books = source.Books
    body  = vars(books)
    hints = type_hints(books.go, books)
    marks = [hints[name].__metadata__[0] for name in "abc"]
    assert [mark.encoder for mark in marks] == [
        body["format"], body["shout"], None,
    ]
    assert marks[2].style is QueryStyle.COMMA
    assert (hints["d"], hints["e"]) == (source.date | None, list[int])


def test_only_plain_functions_take_priority_over_module_names() -> None:
    source = ModuleType("body_priority")
    exec(
        "from __future__ import annotations\n"
        "from typing import Annotated\n"
        "from endpoint import Query, QueryStyle\n"
        "STYLE = QueryStyle.REPEAT\n"
        "def quiet(value): ...\n"
        "class Books:\n"
        "    STYLE = QueryStyle.COMMA\n"
        "    @staticmethod\n"
        "    def quiet(value): ...\n"
        "    def go(self, q: Annotated[str, Query(encoder=quiet, style=STYLE)]): ...\n",
        source.__dict__,
    )
    books = source.Books
    hints = type_hints(books.go, books)
    mark  = hints["q"].__metadata__[0]
    assert mark.encoder is source.quiet
    assert mark.style is QueryStyle.REPEAT


def test_a_method_does_not_replace_a_cached_forward_reference() -> None:
    source = ModuleType("body_forward")
    exec(
        "from __future__ import annotations\n"
        "from datetime import date\n"
        "from typing import Optional\n"
        "class Books:\n"
        "    def date(self): ...\n"
        "    def go(self, day: Optional['date']): ...\n",
        source.__dict__,
    )
    books = source.Books
    assert type_hints(books.go, books) == {"day": source.date | None}


@pytest.mark.parametrize("kind", ["NewType('N', int)", "TypeVar('N')", "Self"])
def test_a_constant_does_not_hide_a_typing_object(kind: str) -> None:
    source = ModuleType("body_typing")
    exec(
        "from __future__ import annotations\n"
        "from typing import NewType, Self, TypeVar\n"
        f"N = {kind}\n"
        "class Books:\n"
        "    N = 7\n"
        "    def go(self, value: N): ...\n",
        source.__dict__,
    )
    books = source.Books
    assert type_hints(books.go, books) == {"value": source.N}


def test_a_method_never_becomes_the_argument_of_a_type():
    """Even in a class Pydantic makes, which hides its arguments."""
    source = ModuleType("body_argument")
    exec(
        "from __future__ import annotations\n"
        "from datetime import date\n"
        "from typing import Annotated\n"
        "from endpoint import Query\n"
        "from pydantic import BaseModel\n"
        "class Page[T](BaseModel):\n"
        "    rows: list[T]\n"
        "def shout(value): ...\n"
        "class Books:\n"
        "    def date(self): ...\n"
        "    def shout(value): ...\n"
        "    def go(\n"
        "        self,\n"
        "        day: Annotated[date, Query(encoder=shout)],\n"
        "    ) -> Page[date]: ...\n",
        source.__dict__,
    )
    books = source.Books
    hints = type_hints(books.go, books)
    assert hints["return"] is source.Page[source.date]
    assert hints["day"].__origin__ is source.date
    assert hints["day"].__metadata__[0].encoder is vars(books)["shout"]


@pytest.mark.parametrize("day", ["int", "date | None"])
@pytest.mark.parametrize("encoder, sent", [
    ("lambda v: pad(v)",               "module 1.5"),
    ("lambda v: format(v, '.2f')",     "1.50"),
    ("pad",                            "class 1.5"),
    ("lambda v: call(v, encoder=pad)", "module 1.5"),
    ("date",                           "date 1.5"),
    ("json.dumps",                     "1.5"),
    ("TypeAdapter(Real).dump_python",  1.5),
    ("partial(convert, kind=Real)",    1.5),
    ("bound(1)",                       "module 1.5"),
    ("made(1)",                        "module 1.5"),
])
def test_an_encoder_reads_the_names_python_would(encoder, sent, day):
    """Only a bare name is read in the class body."""
    source = ModuleType("body_encoder")
    exec(
        "from __future__ import annotations\n"
        "from datetime import date\n"
        "from functools import partial\n"
        "from typing import Annotated\n"
        "from endpoint import Query\n"
        "from pydantic import TypeAdapter\n"
        "import json\n"
        "Real = float | None\n"
        "def pad(value): return f'module {value}'\n"
        "def convert(value, kind): return TypeAdapter(kind).dump_python(value)\n"
        "def bound(count): return pad\n"
        "def made(count): return pad\n"
        "def call(value, encoder): return encoder(value)\n"
        "class Books:\n"
        "    def pad(value): return f'class {value}'\n"
        "    def date(value): return f'date {value}'\n"
        "    def format(self, value): return 'method'\n"
        "    def json(self): ...\n"
        "    def Real(self): ...\n"
        "    def bound(self, count, more): ...\n"
        "    def made(self): ...\n"
        "    def go(\n"
        "        self,\n"
        f"        q: Annotated[float, Query(encoder={encoder})],\n"
        f"        day: {day},\n"
        "    ): ...\n",
        source.__dict__,
    )
    books = source.Books
    mark  = type_hints(books.go, books)["q"].__metadata__[0]
    assert mark.encoder(1.5) == sent


@pytest.mark.parametrize("given", [
    "operation.get('/price')(price)",
    "made()",
    "inside()",
    "Other.price",
])
def test_an_operation_written_elsewhere_does_not_see_the_class_body(given):
    source = ModuleType("body_elsewhere")
    exec(
        "from __future__ import annotations\n"
        "from typing import Annotated\n"
        "from endpoint import Query, Resource, operation\n"
        "def money(value): ...\n"
        "def price(self, q: Annotated[float, Query(encoder=money)]): ...\n"
        "def made():\n"
        "    @operation.get('/price')\n"
        "    def price(self, q: Annotated[float, Query(encoder=money)]): ...\n"
        "    return price\n"
        "class Other(Resource):\n"
        "    @operation.get('/price')\n"
        "    def price(self, q: Annotated[float, Query(encoder=money)]): ...\n"
        "class Shelf(Resource):\n"
        "    def money(self): ...\n"
        "    def inside():\n"
        "        @operation.get('/price')\n"
        "        def price(\n"
        "            self, q: Annotated[float, Query(encoder=money)],\n"
        "        ): ...\n"
        "        return price\n"
        f"    price = {given}\n",
        source.__dict__,
    )
    shelf = source.Shelf
    hints = type_hints(vars(shelf)["price"].fn, shelf)
    assert hints["q"].__metadata__[0].encoder is source.money


def test_a_name_an_expression_binds_is_not_the_class_bodys():
    source = ModuleType("body_bound")
    exec(
        "from __future__ import annotations\n"
        "from typing import Annotated\n"
        "from endpoint import Query\n"
        "_ = __ = str\n"
        "def pad(value): ...\n"
        "class Books:\n"
        "    def pad(value): ...\n"
        "    def go(\n"
        "        self,\n"
        "        a: Annotated[_, [Query(encoder=pad) for pad in [repr]][0]],\n"
        "        b: Annotated[__, (lambda pad: Query(encoder=pad))(repr)],\n"
        "        c: Annotated[_, Query(encoder=pad)],\n"
        "    ): ...\n",
        source.__dict__,
    )
    books = source.Books
    hints = type_hints(books.go, books)
    marks = [hints[name].__metadata__[0].encoder for name in "abc"]
    assert marks == [repr, repr, vars(books)["pad"]]
    assert {hint.__origin__ for hint in hints.values()} == {str}


def test_quoted_text_without_the_future_import_is_read_in_the_module():
    source = ModuleType("body_quoted")
    exec(
        compile(
            "from typing import Annotated\n"
            "from endpoint import Query\n"
            "def pad(value): ...\n"
            "class Books:\n"
            "    def pad(value): ...\n"
            "    def go(self, q: 'Annotated[str, Query(encoder=pad)]'): ...\n",
            "body_quoted",
            "exec",
            dont_inherit=True,
        ),
        source.__dict__,
    )
    books = source.Books
    hints = type_hints(books.go, books)
    assert hints["q"].__metadata__[0].encoder is source.pad


def test_an_operations_own_type_parameter_wins_over_the_class_body():
    source = ModuleType("body_parameter")
    exec(
        "from __future__ import annotations\n"
        "from typing import Annotated\n"
        "from endpoint import Query\n"
        "class Books:\n"
        "    def pad(value): ...\n"
        "    def go[pad](self, q: Annotated[str, Query(encoder=pad)]): ...\n",
        source.__dict__,
    )
    books       = source.Books
    [parameter] = books.go.__type_params__
    hints       = type_hints(books.go, books)
    assert hints["q"].__metadata__[0].encoder is parameter


def test_a_decorators_own_marker_names_its_own_function():
    source = ModuleType("body_decorated")
    exec(
        "from __future__ import annotations\n"
        "from functools import wraps\n"
        "from typing import Annotated\n"
        "from endpoint import Query\n"
        "def shout(value): ...\n"
        "def marked(fn):\n"
        "    @wraps(fn)\n"
        "    def inner(self, q, r): ...\n"
        "    inner.__annotations__ = {\n"
        "        **fn.__annotations__,\n"
        "        'r': 'Annotated[str, Query(encoder=shout)]',\n"
        "    }\n"
        "    return inner\n"
        "class Books:\n"
        "    def shout(value): ...\n"
        "    @marked\n"
        "    def go(self, q: Annotated[str, Query(encoder=shout)], r): ...\n",
        source.__dict__,
    )
    books = source.Books
    hints = type_hints(books.go, books)
    assert hints["q"].__metadata__[0].encoder is vars(books)["shout"]
    assert hints["r"].__metadata__[0].encoder is source.shout


def test_a_constant_of_the_body_does_not_hide_a_type():
    source = ModuleType("body_constant")
    exec(
        "from __future__ import annotations\n"
        "class Kind: pass\n"
        "Ids = list[str]\n"
        "class Books:\n"
        "    Kind = 'kind'\n"
        "    int  = 3\n"
        "    Ids  = list[int]\n"
        "    def go(self, k: Kind, i: Ids, n: int): ...\n",
        source.__dict__,
    )
    books = source.Books
    assert type_hints(books.go, books) == {
        "k": source.Kind, "i": list[str], "n": int,
    }


@pytest.mark.parametrize("name, annotation", [
    ("list", "list[int]"),
    ("dict", "dict[str, int]"),
    ("type", "type[int]"),
    ("int", "int"),
])
def test_a_class_in_the_body_does_not_hide_a_builtin(name, annotation):
    source = ModuleType("nested_builtin")
    exec(
        "from __future__ import annotations\n"
        "class Books:\n"
        f"    class {name}: pass\n"
        f"    def go(self, x: {annotation}) -> Missing: ...\n",
        source.__dict__,
    )
    books = source.Books
    assert type_hints(books.go, books) == {"x": eval(annotation)}
