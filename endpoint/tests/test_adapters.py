"""Covers the contract every adapter keeps, and what each does alone."""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from collections.abc import Container, Iterable, MutableSet, Set, Sized
from collections import UserString, deque
from array import array
from enum import Enum
from typing import (
    runtime_checkable,
    NamedTuple,
    Annotated,
    TypedDict,
    Generic,
    Literal,
    NewType,
    Protocol,
    Unpack,
    Final,
    Any,
)
import sys

import typing_extensions
import msgspec
import pydantic
import pytest

from endpoint import (
    ResponseValidationError,
    ResponseDecodingError,
    RequestEncodingError,
    ConfigurationError,
    AdapterRegistry,
    DefinitionError,
    MsgspecAdapter,
    PydanticAdapter,
    StdlibAdapter,
    DictAdapter,
    operation,
    type_argument,
    Resource,
    CSVCodec,
    XMLCodec,
    Response,
    Client,
    mount,
)
from endpoint.testing import MockTransport, Route
from endpoint.adapters import fields, type_arguments


ADAPTERS = (
    DictAdapter, StdlibAdapter, PydanticAdapter, MsgspecAdapter, AdapterRegistry,
)
each_adapter = pytest.mark.parametrize("kind", ADAPTERS)


# ── Every Adapter ────────────────────────────────────────────────────────────

@each_adapter
def test_an_empty_body_is_none(kind):
    assert kind().decode(b"", dict) is None


@each_adapter
def test_no_declared_type_gives_the_parsed_value(kind):
    assert kind().decode(b'{"a": [1, null]}', None) == {"a": [1, None]}


@each_adapter
def test_bytes_that_are_not_json_are_a_decoding_error(kind):
    for target in (None, dict):
        with pytest.raises(ResponseDecodingError):
            kind().decode(b"{cut", target)


@each_adapter
def test_bytes_are_sent_as_they_are(kind):
    assert kind().encode(b"\x00raw") == b"\x00raw"


@each_adapter
def test_plain_values_become_json(kind):
    sent = kind().encode({"a": [1, "é", None, True]})
    assert DictAdapter().decode(sent, None) == {"a": [1, "é", None, True]}


@each_adapter
def test_a_value_json_cannot_hold_is_an_encoding_error(kind):
    with pytest.raises(RequestEncodingError):
        kind().encode({"a": object()})


@each_adapter
def test_a_value_holding_itself_is_an_encoding_error(kind):
    circle: list[Any] = []
    circle.append(circle)
    with pytest.raises(RequestEncodingError):
        kind().encode(circle)


def test_the_advice_to_use_a_registry_says_what_it_does_not_read():
    @dataclass
    class Box:
        card: Card

    body = Box(Card(id=1))
    with pytest.raises(RequestEncodingError, match="inside a dataclass"):
        AdapterRegistry().encode(body)
    with pytest.raises(DefinitionError, match="inside a dataclass"):
        AdapterRegistry().decode(b'{"card":{"id":1}}', Box)


def test_a_registry_neither_hashes_nor_compares_a_body_class():
    class Meta(type):
        def __eq__(cls, other):
            raise AssertionError("a body class was compared")

    @dataclass
    class Unhashable(metaclass=Meta):
        id: int

    assert AdapterRegistry().encode([Unhashable(1)]) == b'[{"id": 1}]'


def test_a_registry_writes_a_deeply_nested_body():
    deep: list[Any] = []
    for _ in range(2000):
        deep = [deep]
    assert AdapterRegistry().encode(deep) == StdlibAdapter().encode(deep)


def test_a_dict_adapter_converts_nothing():
    value = {"a": 1}
    assert DictAdapter().convert(value, int) is value


# ── Optional Libraries ───────────────────────────────────────────────────────

@pytest.mark.parametrize("kind, library", [
    (PydanticAdapter, "pydantic"), (MsgspecAdapter, "msgspec"),
])
def test_a_missing_library_says_what_to_install(monkeypatch, kind, library):
    monkeypatch.setitem(sys.modules, library, None)
    with pytest.raises(ConfigurationError) as caught:
        kind()
    assert f"endpoint[{library}]" in str(caught.value)
    assert isinstance(caught.value.__cause__, ImportError)


@pytest.mark.parametrize("library", ["pydantic", "msgspec"])
def test_a_registry_needs_neither_library_until_a_model_does(monkeypatch, library):
    monkeypatch.setitem(sys.modules, library, None)
    assert AdapterRegistry().decode(b"[1]", list[int]) == [1]


# ── Standard Library ─────────────────────────────────────────────────────────

class Size(Enum):
    SMALL = "s"


@dataclass
class Crate:
    size:   Size
    packed: date
    price:  Decimal                 = Decimal(0)
    tags:   frozenset[str]          = frozenset()
    state:  Literal["open", "shut"] = "open"
    label:  str                     = field(default="made", init=False)


CRATE = Crate(Size.SMALL, date(2026, 1, 2), Decimal("1.10"), frozenset({"a"}))


def test_a_dataclass_survives_a_round_trip():
    adapter = StdlibAdapter()
    assert adapter.decode(adapter.encode(CRATE), Crate) == CRATE


def test_a_field_the_constructor_does_not_take_is_not_read():
    body  = b'{"size": "s", "packed": "2026-01-02", "label": "sent"}'
    crate = StdlibAdapter().decode(body, Crate)
    assert crate.label == "made"


@pytest.mark.parametrize("value, target, message", [
    ("up", Literal["open"], "is not one of"),
    (1, None.__class__, "expected null"),
    ("x", list[int], "expected a list"),
    ([1], tuple[int, int], "expected 2 item"),
    ([1], dict[str, int], "expected an object"),
    ("x", Size, "not a valid Size"),
    ("x", date, "Invalid isoformat"),
    ("x", Decimal, r"\$"),
    ("x", complex, "cannot build complex"),
])
def test_a_value_of_another_shape_is_named(value, target, message):
    with pytest.raises(ResponseValidationError, match=message):
        StdlibAdapter().convert(value, target)


@pytest.mark.parametrize("value, target, expected", [
    ("open", Literal["open"], "open"),
    (None, None.__class__, None),
    ([1, "a"], tuple[int, str], (1, "a")),
    ([1, 2], tuple[int, ...], (1, 2)),
    ([1, 1], set[int], {1}),
    (7, NewType("Number", int), 7),
    (date(2026, 1, 2), date, date(2026, 1, 2)),
    ("2026-01-02", Annotated[date, "sent"], date(2026, 1, 2)),
])
def test_a_value_is_built_into_its_type(value, target, expected):
    assert StdlibAdapter().convert(value, target) == expected


@dataclass
class Unresolvable:
    other: Missing  # noqa: F821 -- the missing name is the test


def test_an_annotation_that_names_nothing_is_a_definition_error():
    with pytest.raises(DefinitionError, match="Unresolvable"):
        StdlibAdapter().decode(b'{"other": 1}', Unresolvable)


type Lazy  = list[Missing]  # noqa: F821 -- the missing name is the test
type Wrong = date.Missing


@dataclass
class Aliased:
    other: Lazy


@dataclass
class Dotted:
    other: date.Missing


@dataclass
class Unparsed:
    other: "list[int"  # noqa: F722 -- the bad text is the test


@pytest.mark.parametrize("value, target", [
    ([1], Lazy),
    (1, Wrong),
    ({"other": [1]}, Aliased),
    ({"other": 1}, Dotted),
    ({"other": 1}, Unparsed),
])
def test_any_annotation_that_cannot_be_resolved_is_a_definition_error(
    value, target,
):
    with pytest.raises(DefinitionError, match="cannot be resolved"):
        StdlibAdapter().convert(value, target)


@dataclass
class Nested:
    inside: Nested | None = None


def test_a_body_nested_deeper_than_its_type_can_follow_is_refused():
    body = b'{"inside": ' * 900 + b"null" + b"}" * 900
    with pytest.raises((ResponseValidationError, ResponseDecodingError)):
        StdlibAdapter().decode(body, Nested)


@pytest.mark.parametrize("value, target, expected", [
    ({"s": 1}, dict[Size, int], {Size.SMALL: 1}),
    ({"2026-01-02": 1}, dict[date, int], {date(2026, 1, 2): 1}),
    ({"1": 1}, dict[int, int], {"1": 1}),
    ({"a": 1}, dict[str, int], {"a": 1}),
])
def test_a_mapping_builds_its_keys(value, target, expected):
    assert StdlibAdapter().convert(value, target) == expected


def test_a_key_that_is_not_its_type_is_refused():
    with pytest.raises(ResponseValidationError, match="not a valid Size"):
        StdlibAdapter().convert({"x": 1}, dict[Size, int])


def test_a_new_type_is_read_as_the_type_it_names():
    built = StdlibAdapter().convert("2026-01-02", NewType("Day", date))
    assert built == date(2026, 1, 2)


@dataclass
class Sent:
    on:    Final[date]
    again: Final[NewType("Again", date)]


def test_a_final_field_is_built_into_its_type():
    body  = {"on": "2026-01-02", "again": "2026-01-03"}
    built = StdlibAdapter().convert(body, Sent)
    assert built == Sent(date(2026, 1, 2), date(2026, 1, 3))


# ── Pydantic And The Registry ────────────────────────────────────────────────

class Card(pydantic.BaseModel):
    id: int


class Coin(msgspec.Struct):
    id: int


def test_an_unhashable_type_is_still_validated():
    limited = Annotated[int, pydantic.Field(json_schema_extra={"a": []}), []]
    assert PydanticAdapter().decode(b"3", limited) == 3


def test_one_registry_builds_and_writes_each_librarys_models():
    adapter = AdapterRegistry()
    for kind in (Card, Coin):
        built = adapter.decode(b'{"id": 1}', kind)
        assert type(built) is kind
        assert adapter.convert({"id": 1}, kind) == built
        assert DictAdapter().decode(adapter.encode(built), None) == {"id": 1}


@pytest.mark.parametrize("model", [Card, Coin])
def test_a_registry_finds_the_model_behind_a_new_type(model):
    named = NewType("Named", model)
    assert type(AdapterRegistry().decode(b'{"id": 1}', named)) is model


Text = NewType("Text", str)


class Texts(Resource):
    @operation("GET", "/text")
    def read(self) -> Text: ...


class TextApi(Client):
    HOST = "https://api.test"

    @mount()
    def texts(self) -> Texts: ...


def test_an_operation_returning_a_new_type_of_text_gives_the_body():
    def answer(request):
        sent = {"content-type": "application/json"}
        return Response(200, sent, b'"abc"', request)

    api = TextApi(transport=MockTransport(fallback=answer))
    assert api.texts.read() == '"abc"'


class Fixed:
    """An adapter for one type, which cannot build from plain values."""

    def decode(self, content, target):
        return "decoded"

    def encode(self, value):
        return b"encoded"


def test_a_registered_adapter_serves_only_the_types_it_matches():
    adapter = AdapterRegistry()
    adapter.register(lambda kind: kind is complex, Fixed())
    assert adapter.decode(b"1", complex) == "decoded"
    assert adapter.encode(1j) == b"encoded"
    assert adapter.decode(b"1", int) == 1
    assert adapter.encode(1) == b"1"
    with pytest.raises(DefinitionError, match="Fixed has no convert"):
        adapter.convert("1", complex)


# ── Generic Bases, Aliases And Unions ────────────────────────────────────────

@dataclass
class Dot:
    id: int


@dataclass
class Listed[T]:
    items: list[T]


@dataclass
class Counted[T](Listed[T]):
    total: int = 0


@dataclass
class DotList(Listed[Dot]): ...


@dataclass
class DotPage(Counted[Dot]): ...


type Tree  = dict[str, Tree] | list[Tree] | int
type Left  = Dot | list[Right]
type Right = Dot | list[Left]


@pytest.mark.parametrize("kind", [DotList, DotPage])
def test_a_dataclass_fills_the_generic_one_it_extends(kind):
    built = StdlibAdapter().decode(b'{"items": [{"id": 1}]}', kind)
    assert built == kind([Dot(1)])


@pytest.mark.parametrize("target", [Tree, Left])
def test_a_registry_opens_a_recursive_alias_once(target):
    value = AdapterRegistry().decode(b"[[1]]" if target is Tree else b"[]", target)
    assert value == ([[1]] if target is Tree else [])


class Paged[T](TypedDict):
    items: list[T]


class DotPaged(Paged[Dot]):
    total: int


def test_a_typed_dict_fills_and_joins_a_union_like_a_dataclass():
    decode = StdlibAdapter().decode
    body   = b'{"items": [{"id": 1}], "total": 1}'
    assert decode(body, DotPaged) == {"items": [Dot(1)], "total": 1}
    assert decode(body, Annotated[Cat, "x"] | DotPaged)["items"] == [Dot(1)]


@dataclass
class Boxed[T]:
    item: T


@dataclass
class LaterBox(Boxed["Later"]): ...


@dataclass
class LaterList(Boxed[list["Later"]]): ...


class LaterPaged(Paged["Later"]): ...


@dataclass
class Later:
    id: int


@dataclass
class NowhereBox(Boxed["Nowhere"]): ...  # noqa: F821 -- the missing name


@pytest.mark.parametrize("value, target, expected", [
    ({"item": {"id": 1}}, LaterBox, LaterBox(Later(1))),
    ({"item": [{"id": 1}]}, LaterList, LaterList([Later(1)])),
    ({"items": [{"id": 1}]}, LaterPaged, {"items": [Later(1)]}),
])
def test_a_type_a_base_names_as_text_is_built(value, target, expected):
    assert StdlibAdapter().convert(value, target) == expected


def test_a_name_a_base_cannot_resolve_is_a_definition_error():
    with pytest.raises(DefinitionError, match="cannot be resolved"):
        StdlibAdapter().convert({"item": 1}, NowhereBox)


@dataclass
class Row[*Ts]:
    cells: tuple[*Ts]


type Many[A, *Ts] = tuple[A, *Ts]


@pytest.mark.parametrize("value, target, expected", [
    ({"cells": [1, "a"]}, Row[int, str], Row((1, "a"))),
    ({"cells": [1, "a"]}, Row, Row((1, "a"))),
    ([1, "a", "2026-01-02"], Many[int, str, date], (1, "a", date(2026, 1, 2))),
])
def test_a_variadic_parameter_takes_all_its_arguments(value, target, expected):
    assert StdlibAdapter().convert(value, target) == expected


# From typing_extensions, since Python 3.12 cannot write ``[T = Dot]``.
Kept  = typing_extensions.TypeVar("Kept", default=Dot)
Items = typing_extensions.TypeAliasType("Items", list[Kept], type_params=(Kept,))


@dataclass
class Page(Generic[Kept]):  # noqa: UP046
    item: Kept


type Pages = Page


@pytest.mark.parametrize("value, target, expected", [
    ({"item": {"id": 1}}, Page, Page(Dot(1))),
    ({"item": {"id": 1}}, Pages, Page(Dot(1))),
    ([{"id": 1}], Items, [Dot(1)]),
])
def test_a_bare_generic_takes_its_parameters_default(value, target, expected):
    assert StdlibAdapter().convert(value, target) == expected


def test_a_dataclass_names_a_class_of_its_own():
    @dataclass
    class Owner:
        class Kind(Enum):
            A = "a"

        kind: "Kind"

    built = StdlibAdapter().convert({"kind": "a"}, Owner)
    assert built.kind is Owner.Kind.A


@dataclass
class Nests[*Ts]:
    keyed:  dict[str, tuple[Dot, *Ts]] = field(default_factory=dict)
    rows:   list[tuple[date, *Ts]]     = field(default_factory=list)
    lists:  list[tuple[*Ts]]           = field(default_factory=list)
    maybe:  tuple[*Ts] | None          = None
    led:    tuple[date, *Ts]           = ()
    closed: tuple[*Ts, date]           = ()


type Listing[*Ts] = list[tuple[*Ts]]
type Perhaps[*Ts] = tuple[*Ts] | None


@pytest.mark.parametrize("name, sent, built", [
    ("keyed", {"k": [{"id": 1}, "x"]}, {"k": (Dot(1), "x")}),
    ("rows", [["2026-01-02", 1]], [(date(2026, 1, 2), 1)]),
    ("lists", [[1, "a"]], [(1, "a")]),
    ("maybe", [1, "a"], (1, "a")),
    ("led", ["2026-01-02", "a", "b"], (date(2026, 1, 2), "a", "b")),
    ("led", ["2026-01-02"], (date(2026, 1, 2),)),
    ("closed", ["a", "2026-01-02"], ("a", date(2026, 1, 2))),
])
def test_an_unfilled_variadic_keeps_the_rest_of_its_annotation(
    name, sent, built,
):
    made = StdlibAdapter().convert({name: sent}, Nests)
    assert getattr(made, name) == built


@pytest.mark.parametrize("value, target", [
    ({"lists": "nope"}, Nests),
    ({"maybe": "nope"}, Nests),
    ({"led": ["no"]}, Nests),
    ({"led": []}, Nests),
    ({"closed": ["2026-01-02", "a"]}, Nests),
    ("nope", Listing),
    ("nope", Perhaps),
])
def test_an_unfilled_variadic_still_refuses_another_shape(value, target):
    with pytest.raises(ResponseValidationError):
        StdlibAdapter().convert(value, target)


@pytest.mark.parametrize("target", [
    tuple[int, *tuple[str, ...]],
    tuple[int, Unpack[tuple[str, ...]]],
])
def test_a_written_unpacked_tuple_takes_any_number_of_items(target):
    convert = StdlibAdapter().convert
    assert convert([1], target) == (1,)
    assert convert([1, "a", "b"], target) == (1, "a", "b")
    with pytest.raises(ResponseValidationError):
        convert([], target)


def test_annotations_are_resolved_once_for_a_class(monkeypatch):
    @dataclass
    class Row:
        id: int

    calls = []
    real  = fields.get_type_hints
    monkeypatch.setattr(
        fields, "get_type_hints",
        lambda *args, **kwargs: calls.append(1) or real(*args, **kwargs),
    )
    rows = StdlibAdapter().decode(b'[{"id": 1}, {"id": 2}, {"id": 3}]', list[Row])
    assert (len(rows), len(calls)) == (3, 1)


@pytest.mark.parametrize("error", [TypeError, ValueError])
def test_a_model_that_refuses_its_values_is_a_validation_error(error):
    @dataclass
    class Strict:
        size: int

        def __post_init__(self):
            raise error("no")

    with pytest.raises(ResponseValidationError, match="Strict refused it"):
        StdlibAdapter().decode(b'{"size": 1}', Strict)


@pytest.mark.parametrize("codec, content", [
    (XMLCodec(), b"<row><size>3</size></row>"),
    (CSVCodec(), b"size\n3\n"),
])
def test_optional_text_is_read_as_its_one_type(codec, content):
    @dataclass
    class Plain:
        size: int

    @dataclass
    class Optional:
        size: int | None = None

    @dataclass
    class Several:
        size: int | float | None = None

    value   = codec.decode(content, None)
    adapter = StdlibAdapter()
    row     = value[0] if isinstance(value, list) else value
    assert adapter.convert(row, Optional).size == adapter.convert(row, Plain).size
    with pytest.raises(ResponseValidationError):
        adapter.convert(row, Several)
    assert adapter.decode(b'{"size": 3}', Optional) == Optional(3)
    assert adapter.decode(b'{"size": null}', Optional) == Optional(None)


@dataclass
class Cat:
    name: str = ""
    meow: int = 0


@dataclass
class Dog:
    name: str = ""
    bark: int = 0


def test_a_union_takes_the_member_that_knows_the_most_keys():
    decode = StdlibAdapter().decode
    assert decode(b'{"bark": 3}', Cat | Dog) == Dog(bark=3)
    assert decode(b'{"name": "a", "bark": 3}', Cat | Dog) == Dog("a", 3)
    assert decode(b'{"name": "a"}', Cat | Dog) == Cat("a")
    assert decode(b'{"name": "a"}', Dog | Cat) == Dog("a")


type Id    = str
type Maybe = str | None
type Pet   = Cat | Dog


@pytest.mark.parametrize("text", [
    Id, Maybe, NewType("DotId", str), Annotated[str, "x"],
])
def test_a_union_does_not_take_an_object_as_text_that_has_a_name(text):
    assert StdlibAdapter().convert({"id": 1}, text | Dot) == Dot(1)
    assert StdlibAdapter().convert("a", text | Dot) == "a"


def test_a_union_behind_an_alias_is_ranked_with_the_rest():
    convert = StdlibAdapter().convert
    assert convert({"bark": 2}, Pet | Dot) == Dog(bark=2)
    assert convert({"id": 2}, Pet | Dot) == Dot(2)
    assert convert(None, Maybe | Dot) is None


BUILT: list[str] = []


@dataclass
class Add:
    left: Add | Mul | int
    op:   Literal["add"]

    def __post_init__(self):
        BUILT.append(self.op)


@dataclass
class Mul:
    left: Add | Mul | int
    op:   Literal["mul"]

    def __post_init__(self):
        BUILT.append(self.op)


def test_a_member_whose_tag_is_wrong_is_not_built():
    value: Any = 1
    for _ in range(10):
        value = {"left": value, "op": "mul"}
    BUILT.clear()
    assert isinstance(StdlibAdapter().convert(value, Add | Mul), Mul)
    assert BUILT == ["mul"] * 10
    with pytest.raises(ResponseValidationError, match="'div' is not a value"):
        StdlibAdapter().convert({"left": 1, "op": "div"}, Add | Mul)


class Pointer[T](pydantic.BaseModel):
    url: str = ""


class Special[U](Pointer[U]): ...


class ManyOf[U](Pointer[list[U]]): ...


class NamesDot(Pointer["Dot"]): ...


@pytest.mark.parametrize("value, filled", [
    (Special[Dot](), Dot),
    (ManyOf[Dot](), list[Dot]),
    (NamesDot(), Dot),
])
def test_a_parameter_passes_through_a_generic_pydantic_subclass(value, filled):
    assert type_argument(value, Pointer) == filled


# The same reason: Python 3.12 cannot write ``[B = list[A]]``.
First = typing_extensions.TypeVar("First")  # typing: ignore[module-typevar]
Rest  = typing_extensions.TypeVar(  # typing: ignore[module-typevar]
    "Rest", default=list[First],
)


@dataclass
class Holds(Generic[First, Rest]):  # noqa: UP046
    items: Rest


@dataclass
class HoldsDots(Holds[Dot]): ...


def test_a_default_naming_an_earlier_parameter_is_filled():
    built = StdlibAdapter().convert({"items": [{"id": 1}]}, HoldsDots)
    assert built.items == [Dot(1)]


@dataclass
class Trailed[*Ts, T]:
    cells: tuple[*Ts]
    last:  T


@dataclass
class Trailing(Trailed[int, str, Dot]): ...


@dataclass
class PassedOn[*Us](Trailed[*Us, Dot]): ...


@dataclass
class PassedDown(PassedOn[int, str]): ...


@pytest.mark.parametrize("kind", [Trailing, PassedDown])
def test_a_variadic_base_does_not_shift_the_parameters_after_it(kind):
    body  = {"cells": [1, "a"], "last": {"id": 1}}
    built = StdlibAdapter().convert(body, kind)
    assert built == kind((1, "a"), Dot(1))


@dataclass
class TwoCells(Row[int, Dot]): ...


def test_a_variadic_base_takes_all_its_arguments():
    built = StdlibAdapter().convert({"cells": [1, {"id": 1}]}, TwoCells)
    assert built.cells == (1, Dot(1))


class Defaulted(Resource, Generic[Kept]):  # noqa: UP046
    PATH = "/d"

    @operation("GET", "/one")
    def one(self) -> Kept: ...


class DefaultedApi(Client):
    HOST = "https://api.test"

    @mount()
    def bare(self) -> Defaulted: ...


class Forwarded(Page[Kept]): ...


@pytest.mark.parametrize("value, filled", [
    (Defaulted.__new__(Defaulted), Dot),
    (Page(1), Dot),
    (Page[int](1), int),
    (Forwarded(1), Dot),
    (Forwarded[int](1), int),
])
def test_a_class_is_filled_by_its_own_default(value, filled):
    generic = Defaulted if isinstance(value, Defaulted) else Page
    assert type_argument(value, generic) is filled


def test_a_component_mounted_bare_returns_its_default_model():
    route = Route.json("GET", "/d/one", {"id": 1})
    api   = DefaultedApi(transport=MockTransport([route]))
    assert api.bare.one() == Dot(1)


def test_an_argument_written_out_wins_over_the_default():
    assert StdlibAdapter().convert({"item": 1}, Page[int]) == Page(1)


@pytest.mark.parametrize("value, target, expected", [
    ([{"id": 1}], Iterable[Dot], [Dot(1)]),
    ([1, 1], Set[int], {1}),  # typing: ignore[typing-generic] -- abc
    ([1, 1], MutableSet[int], {1}),
    ([1], deque[int], deque([1])),
])
def test_a_collection_is_built_as_its_declared_type(value, target, expected):
    built = StdlibAdapter().convert(value, target)
    assert built == expected
    assert type(built) is type(expected)


class Point(NamedTuple):
    x: int
    y: int = 0


@pytest.mark.parametrize("target", [Point, Point | None, list[Point]])
def test_a_named_tuple_is_refused(target):
    value = [[1, 2]] if target == list[Point] else [1, 2]
    with pytest.raises(DefinitionError, match="named tuple Point"):
        StdlibAdapter().convert(value, target)


# A default only a type checker can read, in syntax 3.12 does not have.
UNREADABLE = """
class Two[A, C = Ghost]: pass
class TwoNamed(Two[int, str]): pass

@dataclass
class Holder[A = Ghost]: x: A

@dataclass
class HolderNamed(Holder[int]): pass
"""


@pytest.fixture
def unreadable():
    if sys.version_info < (3, 13):
        pytest.skip("type parameter defaults need Python 3.13")
    names = {"__name__": __name__, "dataclass": dataclass}
    exec(UNREADABLE, names)  # noqa: S102 -- this file's own text
    return names


def test_an_unreadable_default_is_not_read_for_a_written_argument(unreadable):
    two    = unreadable["Two"]
    filled = type_arguments(unreadable["TwoNamed"], two)
    assert list(filled.values()) == [int, str]
    built = StdlibAdapter().convert({"x": 1}, unreadable["HolderNamed"])
    assert built.x == 1


def test_an_unreadable_default_that_is_needed_is_a_definition_error(
    unreadable,
):
    with pytest.raises(DefinitionError, match="cannot be resolved"):
        StdlibAdapter().convert({"x": 1}, unreadable["Holder"])


class Linked[*Ts]: ...


class LinkedOn[*Us](Linked[*Us]): ...


class LinkedPair(Linked[int, str]): ...


class LinkedLast[U](Linked[U, int]): ...


@pytest.mark.parametrize("value", [LinkedOn[int](), Linked[int]()])
def test_a_variadic_given_one_type_is_that_type(value):
    assert type_argument(value, Linked) is int


@pytest.mark.parametrize("value", [
    Linked[int, str](),
    LinkedOn[int, str](),
    LinkedPair(),
    LinkedLast(),
    LinkedLast[str](),
])
def test_a_variadic_given_several_types_has_no_one_argument(value):
    with pytest.raises(DefinitionError, match="does not say what fills"):
        type_argument(value, Linked)


Texted   = typing_extensions.TypeVar(  # typing: ignore[module-typevar]
    "Texted", default="Dot",
)
Unfound  = typing_extensions.TypeVar(  # typing: ignore[module-typevar]
    "Unfound", default="Nowhere",  # noqa: F821 -- the missing name
)
Narrowed = typing_extensions.TypeVar(  # typing: ignore[module-typevar]
    "Narrowed", default=Dot,
)


class Records[T](Resource[T]):
    PATH = "/r"

    @operation("GET", "/one")
    def one(self) -> T: ...


class NamedByText(Records[Texted], Generic[Texted]): ...  # noqa: UP046


class NamedByNothing(Records[Unfound], Generic[Unfound]): ...  # noqa: UP046


class Narrowing(Records[Narrowed], Generic[Narrowed]): ...  # noqa: UP046


class OwnText(Resource[Texted], Generic[Texted]):  # noqa: UP046
    PATH = "/r"

    @operation("GET", "/one")
    def one(self) -> Texted: ...


class OwnNothing(Resource[Unfound], Generic[Unfound]):  # noqa: UP046
    PATH = "/r"

    @operation("GET", "/one")
    def one(self) -> Unfound: ...


class DefaultsApi(Client):
    HOST = "https://api.test"

    @mount()
    def text(self) -> NamedByText: ...

    @mount()
    def nothing(self) -> NamedByNothing: ...

    @mount()
    def narrowing(self) -> Narrowing: ...

    @mount()
    def own_text(self) -> OwnText: ...

    @mount()
    def own_nothing(self) -> OwnNothing: ...


def defaults_api() -> DefaultsApi:
    route = Route.json("GET", "/r/one", {"id": 1})
    return DefaultsApi(transport=MockTransport([route]))


@pytest.mark.parametrize("name", ["text", "narrowing", "own_text"])
def test_a_component_mounted_bare_fills_its_bases_from_its_default(name):
    assert getattr(defaults_api(), name).one() == Dot(1)


def test_a_default_that_names_nothing_never_returns_unbuilt_data():
    for name in ("nothing", "own_nothing"):
        with pytest.raises(DefinitionError, match="does not fill"):
            getattr(defaults_api(), name).one()


@dataclass(slots=True)
class Slotted(Generic[Narrowed]):  # noqa: UP046
    url: str = ""


class Struct(msgspec.Struct, Generic[Narrowed]):
    url: str = ""


@pytest.mark.parametrize("value", [Slotted[int](), Struct[int](), Slotted()])
def test_a_default_does_not_stand_in_for_an_argument_that_may_be_lost(value):
    with pytest.raises(DefinitionError, match="does not say what fills"):
        type_argument(value, type(value))


def test_an_unreadable_default_does_not_hide_a_written_argument(unreadable):
    names = dict(unreadable)
    exec("class Sole[D = Ghost]: pass", names)  # noqa: S102 -- fixed text
    sole = names["Sole"]
    assert type_argument(sole[int](), sole) is int


@runtime_checkable
class HasName(Protocol):
    name: str


class Named:
    name = "x"


@pytest.mark.parametrize("target", [HasName, HasName | None])
def test_a_protocol_with_a_data_member_takes_what_satisfies_it(target):
    value = Named()
    assert StdlibAdapter().convert(value, target) is value


class Positive(list[int]):
    def __init__(self, items: Iterable[int] = ()) -> None:
        super().__init__(items)
        if any(item < 0 for item in self):
            raise ValueError("negative")


def test_a_collection_that_refuses_its_items_is_a_validation_error():
    with pytest.raises(ResponseValidationError, match="negative"):
        StdlibAdapter().convert([-1], Positive)


HELD = object()


@pytest.mark.parametrize("value, target, expected", [
    ("ab", Container, "ab"),
    ({"a": 1}, Sized, {"a": 1}),
    ([1], UserString, [1]),
    ([1], array, [1]),
    ([1], range, [1]),
    ([1], memoryview, [1]),
])
def test_a_type_that_is_not_built_from_a_list_is_left_as_it_was(
    value, target, expected,
):
    built = StdlibAdapter().convert(value, target)
    assert built == expected
    assert type(built) is type(expected)
