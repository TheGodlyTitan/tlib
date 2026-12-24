"""Covers the contract every adapter keeps, and what each does alone."""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Annotated, Any, Literal, NewType, TypedDict
import sys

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
    CSVCodec,
    XMLCodec,
)
from endpoint.adapters import fields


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


@dataclass
class Nested:
    inside: Nested | None = None


def test_a_body_nested_deeper_than_its_type_can_follow_is_refused():
    body = b'{"inside": ' * 900 + b"null" + b"}" * 900
    with pytest.raises((ResponseValidationError, ResponseDecodingError)):
        StdlibAdapter().decode(body, Nested)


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


# ── msgspec ──────────────────────────────────────────────────────────────────

def test_a_body_that_is_not_utf_8_is_a_decoding_error():
    with pytest.raises(ResponseDecodingError):
        MsgspecAdapter().decode(b'{"page": "\xff"}', dict)


class Deleted(msgspec.Struct):
    id: str


class Broken(msgspec.Struct):
    size: "Missing"  # noqa: F821 -- the missing name is the test


@pytest.mark.parametrize("target", [Coin | Deleted, Broken])
def test_a_type_msgspec_cannot_build_is_a_definition_error(target):
    with pytest.raises(DefinitionError, match="cannot build"):
        MsgspecAdapter().decode(b"{}", target)
    with pytest.raises(DefinitionError, match="cannot build"):
        MsgspecAdapter().convert({}, target)


class Link(msgspec.Struct):
    child: "Link | None" = None


def test_a_value_nested_too_deeply_to_convert_is_a_validation_error():
    deep: dict[str, Any] = {}
    for _ in range(100_000):
        deep = {"child": deep}
    with pytest.raises(ResponseValidationError):
        MsgspecAdapter().convert(deep, Link)


class Reading(msgspec.Struct):
    value: float
    note: str | None = None


@pytest.mark.parametrize("value", [
    {"x": float("nan")},
    [None, {"x": float("-inf")}],
    Reading(float("inf")),
])
def test_a_float_json_cannot_hold_is_not_sent_as_null(value):
    with pytest.raises(RequestEncodingError, match="Out of range float"):
        MsgspecAdapter().encode(value)


def test_a_null_beside_finite_floats_is_still_sent():
    sent = MsgspecAdapter().encode([Reading(1.5), msgspec.Raw(b"null")])
    assert sent == b'[{"value":1.5,"note":null},null]'


def test_a_byte_order_mark_is_read_past_when_a_type_is_declared():
    assert MsgspecAdapter().decode(b"\xef\xbb\xbf[1]", list[int]) == [1]


class Narrow(pydantic.BaseModel):
    x: int


class Wide(pydantic.BaseModel):
    x: int
    y: int = 0


@pytest.mark.parametrize("wrap", [lambda union: union, lambda union: list[union]])
def test_a_union_is_validated_in_its_own_order(wrap):
    adapter = PydanticAdapter()
    value   = [{"x": 1}] if wrap(int) == list[int] else {"x": 1}
    adapter.convert(value, wrap(Narrow | Wide))
    built = adapter.convert(value, wrap(Wide | Narrow))
    assert type(built[0] if isinstance(built, list) else built) is Wide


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
