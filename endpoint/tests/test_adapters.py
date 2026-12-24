"""Covers the contract every adapter keeps, and what each does alone."""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import (
    Annotated,
    Any,
    Generic,
    Literal,
    NewType,
    TypedDict,
    TypeVar,
    Unpack,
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
    Resource,
    CSVCodec,
    XMLCodec,
    Response,
    Client,
    mount,
)
from endpoint.testing import MockTransport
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


@pydantic.dataclasses.dataclass
class Aliased:
    card_name: str        = pydantic.Field("unnamed", alias="cardName")
    note:      str | None = None


@dataclass
class Restated(Aliased):
    extra: int = 5


def test_a_pydantic_dataclass_is_sent_by_alias():
    sent = PydanticAdapter().encode([Aliased(cardName="x")])
    assert sent == b'[{"cardName": "x"}]'


def test_a_stdlib_subclass_of_a_pydantic_dataclass_keeps_its_own_fields():
    sent = PydanticAdapter().encode(Restated(card_name="x"))
    assert b'"extra": 5' in sent


Held = TypeVar("Held")


@pydantic.dataclasses.dataclass
class Boxed(Generic[Held]):  # noqa: UP046  # Pydantic 2.4.2 cannot read `[T]`.
    held_item: Held = pydantic.Field(alias="heldItem")


@pytest.mark.parametrize("kind", [Aliased, list[Aliased], Aliased | None])
def test_a_registry_reads_and_sends_a_pydantic_dataclass_by_alias(kind):
    body    = b'{"cardName": "x"}'
    body    = b"[" + body + b"]" if kind == list[Aliased] else body
    adapter = AdapterRegistry()
    assert adapter.encode(adapter.decode(body, kind)) == body


def test_a_registry_finds_a_generic_pydantic_dataclass():
    adapter = AdapterRegistry()
    built   = adapter.decode(b'{"heldItem": "1"}', Boxed[int])
    assert adapter.encode(built) == b'{"heldItem": 1}'


def test_a_registry_leaves_a_stdlib_subclass_of_a_pydantic_dataclass():
    adapter = AdapterRegistry()
    built   = adapter.decode(b'{"card_name": "x", "extra": 2}', Restated)
    assert adapter.encode(built) == b'{"card_name": "x", "extra": 2}'


class Plain: ...


@pytest.mark.parametrize("target", [Plain, Coin, list["Nope"]])  # noqa: F821
def test_a_type_pydantic_cannot_build_is_a_definition_error(target):
    with pytest.raises(DefinitionError):
        PydanticAdapter().decode(b"{}", target)
    with pytest.raises(DefinitionError):
        PydanticAdapter().convert({}, target)


def test_bad_text_in_a_top_level_json_is_not_a_bad_body():
    with pytest.raises(ResponseValidationError):
        PydanticAdapter().decode(b'"{bad"', pydantic.Json)
    with pytest.raises(ResponseDecodingError):
        PydanticAdapter().decode(bytearray(b"{bad"), pydantic.Json)


def test_pydantic_reads_past_a_byte_order_mark():
    assert PydanticAdapter().decode(b"\xef\xbb\xbf[1]", list[int]) == [1]
    with pytest.raises(ResponseDecodingError):
        PydanticAdapter().decode(b"\xef\xbb\xbf", list[int])


@dataclass
class Holder:
    held: Any


class Loose(pydantic.BaseModel):
    value: float = 0
    other: Any   = None


@pydantic.dataclasses.dataclass
class LooseData:
    other: Any = None


@pytest.mark.parametrize("value", [
    {"a": float("nan")},
    Loose(value=float("inf")),
    Holder(Loose(value=float("nan"))),
])
def test_pydantic_refuses_a_float_json_cannot_hold(value):
    with pytest.raises(RequestEncodingError, match="Out of range float"):
        PydanticAdapter().encode(value)


def nan_as_null(value: float) -> float | None:
    return None if value != value else value


class Serialized(pydantic.BaseModel):
    value: Annotated[
        float, pydantic.PlainSerializer(nan_as_null, when_used="json"),
    ]


def test_pydantic_sends_a_null_a_json_serializer_chose():
    sent = PydanticAdapter().encode(Serialized(value=float("nan")))
    assert sent == b'{"value": null}'


@pytest.mark.filterwarnings("ignore:`json_encoders` is deprecated")
def test_pydantic_sends_a_null_a_json_encoder_chose():
    class Encoded(pydantic.BaseModel):
        model_config = pydantic.ConfigDict(json_encoders={float: nan_as_null})

        value: float

    sent = PydanticAdapter().encode(Encoded(value=float("nan")))
    assert sent == b'{"value": null}'


# Newer Pydantic writes these as a null that cannot be told from a chosen one.
@pytest.mark.parametrize("value", [
    Loose(other=float("nan")), LooseData(float("inf")),
])
def test_pydantic_never_writes_the_word_nan_for_an_any_field(value):
    try:
        sent = PydanticAdapter().encode(value)
    except RequestEncodingError:
        return  # Older Pydantic keeps the number, so it is refused.
    assert b'"other": null' in sent


def test_pydantic_still_sends_a_null_beside_other_values():
    value = [Loose(other=[None, "null", Decimal("NaN"), b"x", date(2026, 1, 2)]), None]
    sent  = PydanticAdapter().encode(value)
    assert sent == (
        b'[{"value": 0.0, "other": [null, "null", "NaN", "x", "2026-01-02"]},'
        b" null]"
    )


def test_a_body_too_deep_for_pydantic_to_write_is_an_encoding_error():
    deep: list[Any] = []
    for _ in range(100_000):
        deep = [deep]
    with pytest.raises(RequestEncodingError):
        PydanticAdapter().encode(deep)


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
