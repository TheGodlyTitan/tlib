"""Covers the contract every adapter keeps, and what each does alone."""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from collections.abc import Container, Iterable, MutableSet, Set, Sized
from collections import Counter, OrderedDict, UserString, defaultdict, deque
from array import array
from enum import Enum, Flag, IntEnum, IntFlag
from threading import Thread
from uuid import UUID
from typing import (
    Annotated,
    Any,
    Final,
    Generic,
    Literal,
    NamedTuple,
    NewType,
    NotRequired,
    Protocol,
    Required,
    TypedDict,
    TypeVar,
    Unpack,
    runtime_checkable,
)
import subprocess
import weakref
import typing
import json
import sys
import os
import re
import gc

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
    AsyncResource,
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
from endpoint.adapters import (
    fill_parameters,
    type_arguments,
    open_alias,
    libraries,
    structure,
    fields,
)

from library import BLOCKING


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
    with pytest.raises(ResponseDecodingError):
        kind().decode(b'"\xe9"', None)  # Latin-1


@pytest.mark.parametrize("body", [
    b"\xef\xbb\xbf[1.5]", "[1.5]".encode("utf-16"),
])
def test_json_in_a_unicode_encoding_is_read_with_float_numbers(body):
    [number] = DictAdapter().decode(body, None)
    assert type(number) is float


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


def test_the_advice_does_not_name_an_adapter_the_client_never_set():
    card = msgspec.defstruct("Card", [])()
    with pytest.raises(RequestEncodingError, match="this adapter cannot write"):
        PydanticAdapter().encode({"c": card})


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


def test_a_dict_adapter_writes_ascii_json():
    assert DictAdapter().encode("é") == b'"\\u00e9"'


@pytest.mark.parametrize("value", [
    {"a": float("nan")},
    [float("-inf")],
    float("inf"),
    {float("nan"): 1},
])
def test_a_dict_adapter_refuses_a_number_json_lacks(value):
    message = f"cannot serialise {type(value).__name__} as JSON: Out of range float"
    with pytest.raises(RequestEncodingError, match=message):
        DictAdapter().encode(value)


def test_a_dict_adapter_refuses_a_body_nested_too_deeply():
    deep: list[Any] = []
    for _ in range(100_000):
        deep = [deep]
    with pytest.raises(RequestEncodingError):
        DictAdapter().encode(deep)


@pytest.mark.parametrize("media", [
    "application/x-www-form-urlencoded", "multipart/form-data",
])
def test_a_body_read_through_the_default_adapter_refuses_a_nan(media):
    body = float("nan") if media.startswith("multipart") else {"a": float("nan")}
    api  = TextApi(transport=MockTransport([]))
    with pytest.raises(RequestEncodingError, match="Out of range float"):
        api.request("POST", "/x", dict, body=body, media_type=media)


def test_the_default_adapter_refuses_a_body_nested_too_deeply():
    deep: list[Any] = []
    for _ in range(100_000):
        deep = [deep]
    with pytest.raises(RequestEncodingError):
        StdlibAdapter().encode(deep)


def test_a_text_body_is_sent_as_a_json_string():
    assert StdlibAdapter().encode("a") == b'"a"'


@pytest.mark.parametrize("kind, method, value", [
    (StdlibAdapter,   "convert", "x"),
    (PydanticAdapter, "convert", "x"),
    (PydanticAdapter, "decode",  b'"x"'),
])
def test_a_validation_error_names_the_target_and_keeps_its_cause(
    kind, method, value,
):
    with pytest.raises(ResponseValidationError, match=r"list\[int\]") as caught:
        getattr(kind(), method)(value, list[int])
    assert caught.value.__cause__ is not None


def test_the_registry_looks_each_class_up_once_for_a_body(monkeypatch):
    class Item(msgspec.Struct):
        id: int

    seen = []
    look = libraries.model_libraries

    def spy(kind):
        seen.append(kind)
        return look(kind)

    monkeypatch.setattr(libraries, "model_libraries", spy)
    rows = [Item(1), Item(2), {"more": [Item(3)]}]
    for _ in range(2):
        seen.clear()
        assert AdapterRegistry().encode(rows) == msgspec.json.encode(rows)
        assert seen == [Item]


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


class AnyCase(Enum):
    RED = "red"

    @classmethod
    def _missing_(cls, value):
        text = value.lower()
        return next((member for member in cls if member.value == text), None)


class Renamed(Enum):
    RED = "red"

    @classmethod
    def _missing_(cls, value):
        return {"crimson": cls.RED}[value]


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


class Access(Flag):
    READ  = 1
    WRITE = 2


class Mode(IntFlag):
    READ  = 1
    WRITE = 2


@pytest.mark.parametrize("kind", [Access, Mode])
def test_a_flag_is_read_from_its_number_and_sent_as_it(kind):
    adapter = StdlibAdapter()
    both    = kind.READ | kind.WRITE
    assert adapter.convert(3, kind) is both
    assert adapter.convert(0, kind) is kind(0)
    assert adapter.convert(3, kind | int) is both
    assert adapter.convert([3], kind | list[int]) == [3]
    assert adapter.encode({"perm": both}) == b'{"perm": 3}'
    for wrong in ([3], [], "READ", None):
        with pytest.raises(ResponseValidationError, match="not a valid"):
            adapter.convert(wrong, kind)


class Corner(tuple, Enum):
    TOP = (0, 1)


class Shape(dict, Enum):
    DOT = {"sides": 0}


class Stocked(list, Enum):
    PAIR = [1, 2]


@pytest.mark.parametrize("value, target, expected", [
    ({"sides": 0}, Shape, Shape.DOT),
    ([1, 2], Stocked, Stocked.PAIR),
])
def test_an_enum_that_is_a_collection_is_read_as_an_enum(value, target, expected):
    assert StdlibAdapter().convert(value, target) is expected


@pytest.mark.parametrize("value, target", [
    ({"sides": 1}, Shape), ([1], Stocked), ([5, 6], Corner),
])
def test_a_collection_that_is_no_member_of_its_enum_is_refused(value, target):
    with pytest.raises(ResponseValidationError, match="not a valid"):
        StdlibAdapter().convert(value, target)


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


DAY = date(2026, 1, 2)


@pytest.mark.parametrize("target, expected", [
    (Counter[date], Counter({DAY: 3})),
    (Counter, Counter({"2026-01-02": 3})),
    (OrderedDict[date, int], OrderedDict({DAY: 3})),
    (OrderedDict, OrderedDict({"2026-01-02": 3})),
    (defaultdict[date, int], defaultdict(int, {DAY: 3})),
    (Counter[date] | dict[str, int], Counter({DAY: 3})),
    (Counter[Size] | dict[str, int], {"2026-01-02": 3}),
    (dict, {"2026-01-02": 3}),
])
def test_a_mapping_is_built_as_its_declared_class(target, expected):
    built = StdlibAdapter().convert({"2026-01-02": 3}, target)
    assert built == expected
    assert type(built) is type(expected)


@dataclass
class Tallies[K, V]:
    seen:    Counter[K] = field(default_factory=Counter)
    grouped: defaultdict[K, V] | None = None


def test_a_model_holds_a_counter_and_sends_it_back():
    adapter = StdlibAdapter()
    body    = b'{"seen": {"a": 2}, "grouped": {"a": [1]}}'
    built   = adapter.decode(body, Tallies[str, list[int]])
    assert (built.seen["a"], built.seen["b"]) == (2, 0)
    assert (built.grouped["a"], built.grouped["b"]) == ([1], [])
    del built.grouped["b"]
    assert adapter.encode(built) == body
    assert adapter.convert({}, Tallies[str, int]) == Tallies(Counter())


type Rooted = defaultdict[str, Rooted]


@pytest.mark.parametrize("member, expected", [
    (list[int], []),
    (Annotated[int, "count"], 0),
    (NewType("Count", int), 0),
    (Set[int], set()),  # typing: ignore[typing-generic] -- abc
    (Counter[str], Counter()),
    (defaultdict[str, int], defaultdict(int)),
    (Rooted, defaultdict()),
])
def test_a_missing_key_of_a_defaultdict_makes_an_empty_value(member, expected):
    built = StdlibAdapter().convert({}, defaultdict[str, member])
    assert built["new"] == expected
    assert type(built["new"]) is type(expected)


def test_a_nested_defaultdict_makes_its_own_missing_values():
    built = StdlibAdapter().convert({}, defaultdict[str, defaultdict[str, int]])
    built["a"]["b"] += 1
    assert built == {"a": {"b": 1}}


class Uncalled:
    def __init__(self) -> None:
        raise AssertionError("made for a key that was only read")


@pytest.mark.parametrize("target", [
    defaultdict,
    defaultdict[str, Any],
    defaultdict[str, Uncalled],
    defaultdict[str, Crate],
    defaultdict[str, date],
    defaultdict[str, int | None],
])
def test_a_defaultdict_with_no_plain_empty_value_makes_none(target):
    built = StdlibAdapter().convert({}, target)
    assert type(built) is defaultdict
    with pytest.raises(KeyError):
        built["new"]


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


type NeededDay   = Required[date]
type OptionalDay = NotRequired[date]


class Stay(TypedDict):
    start: NeededDay
    end:   OptionalDay


def test_a_required_marker_behind_an_alias_is_opened():
    built = StdlibAdapter().convert(
        {"start": "2026-01-02", "end": "2026-01-03"}, Stay,
    )
    assert built == {"start": date(2026, 1, 2), "end": date(2026, 1, 3)}


@pytest.mark.parametrize("value, sent", [
    (datetime(2026, 1, 2, 3, 4), b'"2026-01-02T03:04:00"'),
    (time(3, 4), b'"03:04:00"'),
    ({1}, b"[1]"),
])
def test_a_value_json_lacks_is_written_in_its_wire_form(value, sent):
    assert StdlibAdapter().encode(value) == sent


def test_a_dataclass_itself_is_not_written_as_its_defaults():
    @dataclass
    class Defaulted:
        id: int = 1

    with pytest.raises(RequestEncodingError):
        StdlibAdapter().encode(Defaulted)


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


@pytest.mark.parametrize("body", [
    [Card(id=1), Coin(id=2)],
    {"a": Card(id=1), "b": Coin(id=2)},
])
def test_a_body_mixing_libraries_is_an_encoding_error(body):
    with pytest.raises(RequestEncodingError, match="msgspec and pydantic"):
        AdapterRegistry().encode(body)


def test_a_registry_subclasses_own_refusal_is_not_reported_as_mixing():
    class Narrow(AdapterRegistry):
        def pick_adapter(self, found, named):
            raise DefinitionError("not served here")

    with pytest.raises(DefinitionError, match="not served here"):
        Narrow().encode({"id": 1})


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
    with pytest.raises(ConfigurationError, match="Fixed has no convert"):
        adapter.convert("1", complex)


class Answering:
    """An adapter that answers with its own name."""

    def __init__(self, name):
        self.name = name

    def decode(self, content, target):
        return self.name

    def encode(self, value):
        return self.name.encode()


def test_the_latest_registration_wins_and_older_ones_still_apply():
    registry = AdapterRegistry()
    registry.register(lambda kind: kind in (complex, range), Answering("old"))
    registry.register(lambda kind: kind is complex, Answering("new"))
    assert registry.decode(b"1", complex) == "new"
    assert registry.encode(1j)            == b"new"
    assert registry.decode(b"1", range)   == "old"
    assert registry.encode(range(1))      == b"old"


def test_a_registry_keeps_one_adapter_per_library():
    registry = AdapterRegistry()
    assert registry.adapter_for(int) is registry.adapter_for(str)


# ── msgspec ──────────────────────────────────────────────────────────────────

def test_a_body_that_is_not_utf_8_is_a_decoding_error():
    with pytest.raises(ResponseDecodingError):
        MsgspecAdapter().decode(b'{"page": "\xff"}', dict)


def test_a_number_sent_as_text_is_refused_in_json():
    with pytest.raises(ResponseValidationError):
        MsgspecAdapter().decode(b'["7"]', list[int])


class Deleted(msgspec.Struct):
    id: str


class Broken(msgspec.Struct):
    size: "Missing"  # noqa: F821 -- the missing name is the test


@dataclass
class Mistyped:
    title: "str["  # noqa: F722 -- the bad text is the test


class Huge(IntEnum):
    TOP = 2 ** 63


class Sized64(msgspec.Struct):
    size: Huge


@dataclass
class Misnamed:
    title: "json.Missing"


type Branches = dict[str, Branches] | int


@pytest.mark.parametrize("target", [
    Coin | Deleted, Broken, Mistyped, Sized64, Misnamed, Branches,
])
def test_a_type_msgspec_cannot_build_is_a_definition_error(target):
    with pytest.raises(DefinitionError, match="cannot build"):
        MsgspecAdapter().decode(b"{}", target)
    with pytest.raises(DefinitionError, match="cannot build"):
        MsgspecAdapter().convert({}, target)


class Bag(msgspec.Struct):
    items: set[Any]


# msgspec 0.18.4 raises a bare TypeError for a member a set cannot hold.
@pytest.mark.parametrize("body, target", [
    (b"[[1]]", set[Any]),
    (b"[{}]", frozenset[Any]),
    (b'{"items": [[1]]}', Bag),
])
def test_a_set_member_that_cannot_be_hashed_is_a_validation_error(body, target):
    adapter = MsgspecAdapter()
    with pytest.raises(ResponseValidationError):
        adapter.decode(body, target)
    with pytest.raises(ResponseValidationError):
        adapter.convert(json.loads(body), target)


class Unfinished(msgspec.Struct):
    id: int

    def __post_init__(self):
        raise NotImplementedError("not written yet")


def test_a_msgspec_models_own_not_implemented_error_is_left_as_it_is():
    with pytest.raises(NotImplementedError, match="not written yet"):
        MsgspecAdapter().decode(b'{"id": 1}', Unfinished)
    with pytest.raises(NotImplementedError, match="not written yet"):
        MsgspecAdapter().convert({"id": 1}, Unfinished)


class Link(msgspec.Struct):
    child: "Link | None" = None


def test_a_value_nested_too_deeply_to_convert_is_a_validation_error():
    deep: dict[str, Any] = {}
    for _ in range(100_000):
        deep = {"child": deep}
    with pytest.raises(ResponseValidationError):
        MsgspecAdapter().convert(deep, Link)


def look_up_amount(model):
    {"1": 1}[str(Decimal(model.amount.strip()))]


class PricedStruct(msgspec.Struct):
    amount: str | None

    __post_init__ = look_up_amount


@dataclass
class PricedData:
    amount: str | None

    __post_init__ = look_up_amount


@pytest.mark.parametrize("target", [PricedStruct, PricedData])
@pytest.mark.parametrize("body, error", [
    (b'{"amount": "n/a"}', ArithmeticError),
    (b'{"amount": null}', AttributeError),
    (b'{"amount": "7"}', KeyError),
])
def test_an_ordinary_error_from_a_msgspec_models_code_is_a_validation_error(
    target, body, error,
):
    adapter = MsgspecAdapter()
    with pytest.raises(ResponseValidationError) as told:
        adapter.decode(body, target)
    assert isinstance(told.value.__cause__, error)
    with pytest.raises(ResponseValidationError) as told:
        adapter.convert(json.loads(body), target)
    assert isinstance(told.value.__cause__, error)


@pytest.mark.parametrize("value, target", [
    (10 ** 400, float),
    ([10 ** 400], list[float]),
    ({"a": 10 ** 400}, dict[str, float]),
], ids=["alone", "in a list", "in a dict"])
def test_a_whole_number_past_every_float_is_a_validation_error(value, target):
    with pytest.raises(ResponseValidationError):
        MsgspecAdapter().convert(value, target)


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


class Rate(Enum):
    HALF = 0.5


def test_an_enum_msgspec_may_not_write_is_sent_or_an_encoding_error():
    try:
        sent = MsgspecAdapter().encode({"rate": Rate.HALF})
    except RequestEncodingError:
        return                  # msgspec 0.18.4 writes no enum of floats.
    assert sent == b'{"rate":0.5}'


def test_a_null_beside_finite_floats_is_still_sent():
    sent = MsgspecAdapter().encode([Reading(1.5), msgspec.Raw(b"null")])
    assert sent == b'[{"value":1.5,"note":null},null]'


class Shouted(str):
    def __str__(self) -> str:
        return "another text"


@pytest.mark.parametrize("value, sent", [
    (Shouted("x"), b'"x"'),
    ({"s": Shouted("x"), "f": Reading(1.5)},
     b'{"s":"x","f":{"value":1.5,"note":null}}'),
    ([Shouted("x"), None], b'["x",null]'),
])
def test_a_str_subclass_is_sent_as_its_text(value, sent):
    assert MsgspecAdapter().encode(value) == sent
    assert AdapterRegistry().encode([value, Reading(1.5)]).startswith(b"[" + sent)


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
class SentByAlias:
    card_name: str        = pydantic.Field("unnamed", alias="cardName")
    note:      str | None = None


@dataclass
class Restated(SentByAlias):
    extra: int = 5


def test_a_pydantic_dataclass_is_sent_by_alias():
    sent = PydanticAdapter().encode([SentByAlias(cardName="x")])
    assert sent == b'[{"cardName": "x"}]'


def test_a_stdlib_subclass_of_a_pydantic_dataclass_keeps_its_own_fields():
    sent = PydanticAdapter().encode(Restated(card_name="x"))
    assert b'"extra": 5' in sent


Held = TypeVar("Held")


@pydantic.dataclasses.dataclass
class AliasedBox(Generic[Held]):  # noqa: UP046  # Pydantic 2.4.2 cannot read `[T]`.
    held_item: Held = pydantic.Field(alias="heldItem")


@pytest.mark.parametrize("kind", [SentByAlias, list[SentByAlias], SentByAlias | None])
def test_a_registry_reads_and_sends_a_pydantic_dataclass_by_alias(kind):
    body    = b'{"cardName": "x"}'
    body    = b"[" + body + b"]" if kind == list[SentByAlias] else body
    adapter = AdapterRegistry()
    assert adapter.encode(adapter.decode(body, kind)) == body


@dataclass
class HoldsAliases:
    held:  SentByAlias | None             = None
    boxed: AliasedBox[SentByAlias] | None = None


each_standard_walk = pytest.mark.parametrize("kind", [StdlibAdapter, AdapterRegistry])


@each_standard_walk
@pytest.mark.parametrize("body", [
    b'{"held": {"cardName": "x"}}',
    b'{"boxed": {"heldItem": {"cardName": "x"}}}',
])
def test_a_pydantic_dataclass_in_a_standard_one_keeps_its_aliases(kind, body):
    adapter = kind()
    built   = adapter.decode(body, HoldsAliases)
    held    = built.held or built.boxed.held_item
    assert type(held) is SentByAlias
    assert held.card_name == "x"
    assert adapter.encode(built) == body


@dataclass
class Priced:
    in_cents: int = field(metadata={"alias": "inCents"})


def test_a_generic_pydantic_dataclass_still_says_what_fills_it():
    body  = b'{"boxed": {"heldItem": {"cardName": "x"}}}'
    built = StdlibAdapter().decode(body, HoldsAliases)
    assert type_argument(built.boxed, AliasedBox) is SentByAlias


@pydantic.dataclasses.dataclass
class CustomPrice:
    item: Any

    @pydantic.field_serializer("item")
    def send(self, value: Priced) -> dict[str, int]:
        return {"in_cents": value.in_cents}


def test_a_custom_serializer_controls_its_own_keys() -> None:
    body = StdlibAdapter().encode(Holder(CustomPrice(Priced(5))))
    assert json.loads(body) == {"held": {"item": {"in_cents": 5}}}


@dataclass
class Reference[T]:
    url: str


@pydantic.dataclasses.dataclass
class WithReference:
    ref: Reference[Priced]


@dataclass
class HasReference:
    item: WithReference


@each_standard_walk
def test_a_standard_generic_in_a_pydantic_dataclass_keeps_its_type(
    kind: type,
) -> None:
    built = kind().decode(b'{"item": {"ref": {"url": "x"}}}', HasReference)
    assert type_argument(built.item.ref, Reference) is Priced


class Referring(TypedDict):
    ref: Reference[Priced]


@pydantic.dataclasses.dataclass
class RefersToAny(Generic[Held]):  # noqa: UP046  # Pydantic 2.4.2 needs Generic.
    ref: Reference[Held]


@dataclass
class Links(Generic[Held]):             # noqa: UP046  # As above.
    ref: Reference[Held]


@pydantic.dataclasses.dataclass
class ManyReferences:
    maybe:   Reference[Priced] | None           = None
    several: list[Reference[Priced]]            = field(default_factory=list)
    mapped:  dict[str, Reference[Priced]]       = field(default_factory=dict)
    paired:  tuple[int, Reference[Priced]]      = (0, Reference("unset"))
    record:  Referring | None                   = None
    deeper:  WithReference | None               = None
    filled:  RefersToAny[Priced] | None         = None
    linked:  Links[Priced] | None               = None
    dated:   date | list[Reference[Priced]] | None = None
    flagged: Access | Reference[Priced] | None = None


@dataclass
class HasReferences:
    item: ManyReferences


LINK = {"url": "x"}


@each_standard_walk
@pytest.mark.parametrize("name, value, read", [
    ("maybe", LINK, lambda held: held),
    ("several", [LINK], lambda held: held[0]),
    ("mapped", {"a": LINK}, lambda held: held["a"]),
    ("paired", [1, LINK], lambda held: held[1]),
    ("record", {"ref": LINK}, lambda held: held["ref"]),
    ("deeper", {"ref": LINK}, lambda held: held.ref),
    ("filled", {"ref": LINK}, lambda held: held.ref),
    ("linked", {"ref": LINK}, lambda held: held.ref),
    ("dated", [LINK], lambda held: held[0]),
    ("flagged", LINK, lambda held: held),
])
def test_a_standard_generic_keeps_its_type_wherever_pydantic_built_it(
    kind, name, value, read,
):
    built = kind().convert({"item": {name: value}}, HasReferences)
    held  = getattr(built.item, name)
    assert type_argument(read(held), Reference) is Priced


@dataclass
class Weighed:
    grams: int


@dataclass
class Bin(Generic[Held]):               # noqa: UP046  # As above.
    item: Held


@pydantic.dataclasses.dataclass
class EitherBin:
    bin: Bin[Priced] | Bin[Weighed]


def test_a_generic_in_a_union_is_named_for_what_it_holds():
    adapter = StdlibAdapter()
    for item, expected in (({"grams": 1}, Weighed), ({"inCents": 1}, Priced)):
        [built] = adapter.convert([{"bin": {"item": item}}], list[EitherBin])
        assert type(built.bin.item) is expected
        assert type_argument(built.bin, Bin) is expected


@pydantic.dataclasses.dataclass
class Branch:
    ref:    Reference[Priced]
    twigs:  "list[Branch]"  = field(default_factory=list)
    parent: "Branch | None" = field(default=None, repr=False)

    def __post_init__(self):
        for twig in self.twigs:
            twig.parent = self


def test_a_child_that_names_its_parent_is_read_once():
    value   = {"ref": LINK, "twigs": [{"ref": LINK}]}
    [built] = StdlibAdapter().convert([value], list[Branch])
    assert built.twigs[0].parent is built
    assert type_argument(built.twigs[0].ref, Reference) is Priced


@dataclass
class Noted:
    note_text: str        = field(metadata={"alias": "noteText"})
    more:      str | None = None


class Tagged(TypedDict):
    type: str
    note: Noted


@pydantic.dataclasses.dataclass
class Untyped:
    anything: Any           = None
    thing:    object        = None
    bare:     list          = field(default_factory=list)
    typed:    Noted | None  = None
    tagged:   Tagged | None = None


@pytest.mark.parametrize("kind", [StdlibAdapter, AdapterRegistry, PydanticAdapter])
def test_pydantic_writes_all_that_its_own_dataclass_holds(kind):
    note = Noted("x")
    held = Untyped(note, note, [note], note, {"type": "a", "note": note})
    body = kind().encode(Holder([held, AliasedBox[Noted](heldItem=note)]))

    # Only a declared type tells Pydantic of a standard dataclass's alias.
    plain = {"note_text": "x", "more": None}
    assert json.loads(body) == {"held": [
        {
            "anything": plain,
            "thing":    plain,
            "bare":     [plain],
            "typed":    {"noteText": "x"},
            "tagged":   {"type": "a", "note": {"noteText": "x"}},
        },
        {"heldItem": plain},
    ]}


ENDLESS = """
import warnings
warnings.simplefilter("ignore")

from endpoint import (
    AdapterRegistry, PydanticAdapter, RequestEncodingError, StdlibAdapter,
)
from library import AWAITED, BLOCKING
from test_adapters import Holder, Chained

bodies = []
for name, wrap in (
    ("item", lambda link: link),
    ("item", lambda link: {"a": link}),
    ("item", lambda link: Holder(link)),
    ("items", lambda link: [link]),
):
    around = Chained()
    setattr(around, name, wrap(around))
    deep = Chained()
    for _ in range(2_000):
        deep = Chained(**{name: wrap(deep)})
    bodies += [around, deep]

for adapter in (StdlibAdapter, AdapterRegistry, PydanticAdapter):
    for mode in (BLOCKING, AWAITED):
        api = mode.library(mode.mock(), ADAPTER=adapter)
        for body in bodies:
            try:
                mode.run(lambda: api.books.add(Holder(body)))
            except RequestEncodingError:
                print("refused")
"""


@pydantic.dataclasses.dataclass
class Chained:
    item:  Any  = None
    items: list = field(default_factory=list)


def test_a_pydantic_dataclass_without_an_end_is_an_encoding_error():
    # In a process of its own, as one that overflows the stack ends it.
    done = subprocess.run(
        [sys.executable, "-c", ENDLESS],
        env            = {**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)},
        capture_output = True,
        text           = True,
    )
    assert (done.returncode, done.stderr) == (0, "")
    assert done.stdout.split() == ["refused"] * 48


@pydantic.dataclasses.dataclass(config=pydantic.ConfigDict(defer_build=True))
class PutOff:
    card_name: str                = pydantic.Field(alias="cardName")
    after:     "ReadAfter | None" = None


@pydantic.dataclasses.dataclass
class ReadAfter:
    note: str = pydantic.Field("", alias="theNote")


@dataclass
class HoldsPutOff:
    held: PutOff


@each_standard_walk
def test_a_held_pydantic_dataclass_may_be_finished_late(kind):
    body    = b'{"held": {"cardName": "x", "after": {"theNote": "y"}}}'
    adapter = kind()
    assert adapter.encode(adapter.decode(body, HoldsPutOff)) == body


@pydantic.dataclasses.dataclass
class Unresolved:
    held: "NeverDefined"  # noqa: F821 -- the missing name is the test


@dataclass
class HoldsUnresolved:
    item: Unresolved


@each_standard_walk
def test_a_held_pydantic_dataclass_that_cannot_be_built_is_named(kind):
    with pytest.raises(DefinitionError, match="Unresolved"):
        kind().convert({"item": {"held": 1}}, HoldsUnresolved)


def test_a_pydantic_dataclass_is_sent_with_its_own_settings():
    @pydantic.dataclasses.dataclass(
        config=pydantic.ConfigDict(ser_json_timedelta="float"),
    )
    class Timed:
        typed: timedelta
        other: Any

    value = Holder(Timed(timedelta(seconds=2), timedelta(seconds=3)))
    body  = StdlibAdapter().encode(value)
    assert json.loads(body) == {"held": {"typed": 2.0, "other": 3.0}}


@dataclass
class PricedInFull(Priced):
    tax: int = 0


@pydantic.dataclasses.dataclass
class Tare:
    grams: int


@pydantic.dataclasses.dataclass
class TareInFull(Tare):
    ounces: int


@each_standard_walk
@pytest.mark.parametrize("boxed, expected", [
    (AliasedBox[Priced](heldItem=PricedInFull(5, 2)), {"in_cents": 5, "tax": 2}),
    (AliasedBox[Tare](heldItem=TareInFull(1, 2)), {"grams": 1, "ounces": 2}),
])
def test_a_generic_pydantic_dataclass_sends_all_of_what_it_holds(
    kind, boxed, expected,
):
    body = kind().encode(Holder(boxed))
    assert json.loads(body) == {"held": {"heldItem": expected}}


@dataclass
class ByNumber:
    id: int


@pydantic.dataclasses.dataclass
class ByName:
    name: str = ""
    code: int = 0


@pydantic.dataclasses.dataclass
class ByChoice:
    title: str = pydantic.Field("", validation_alias=pydantic.AliasChoices(
        "caption", pydantic.AliasPath("titles", 0),
    ))
    kind:  Literal["choice"] = pydantic.Field("choice", alias="type")


@pydantic.dataclasses.dataclass(
    config=pydantic.ConfigDict(alias_generator=str.upper),
)
class ByGenerator:
    colour: str = ""


@pydantic.dataclasses.dataclass(
    config=pydantic.ConfigDict(populate_by_name=True),
)
class ByEither:
    shade: str = pydantic.Field("", alias="Shade")


@pytest.mark.parametrize("value, expected", [
    ({"name": "x"}, ByName("x")),
    ({"caption": "x"}, ByChoice(caption="x")),
    ({"titles": ["x"]}, ByChoice(caption="x")),
    ({"caption": "x", "kind": "other"}, ByChoice(caption="x")),
    ({"COLOUR": "x"}, ByGenerator(COLOUR="x")),
    ({"Shade": "x"}, ByEither(Shade="x")),
    ({"shade": "x"}, ByEither(Shade="x")),
    ({"id": 1, "title": "x"}, ByNumber(1)),
], ids=str)
def test_a_union_ranks_a_pydantic_dataclass_by_its_aliases(value, expected):
    union = ByName | ByChoice | ByGenerator | ByEither | ByNumber
    assert StdlibAdapter().convert({"a": value}, dict[str, union]) == {"a": expected}


@pydantic.dataclasses.dataclass(config=pydantic.ConfigDict(strict=True))
class Exact:
    on:    date
    sizes: tuple[int, ...] = ()


@pytest.mark.parametrize("on", ["2026-01-02", date(2026, 1, 2)])
def test_a_strict_pydantic_dataclass_still_takes_a_date(on):
    built = StdlibAdapter().convert([{"on": on, "sizes": [1]}], list[Exact])
    assert built == [Exact(date(2026, 1, 2), (1,))]


@dataclass
class HoldsExact:
    held: Exact


@each_standard_walk
@pytest.mark.parametrize("body, field", [
    (b'{"held": {"on": "soon"}}',                         "on"),
    (b'{"held": {}}',                                     "on"),
    (b'{"held": {"on": "2026-01-02", "sizes": ["1"]}}',   r"sizes\.0"),
])
def test_what_a_strict_pydantic_dataclass_refuses_is_named(kind, body, field):
    with pytest.raises(ResponseValidationError, match=rf"\$\.held: .*\n *{field}\n"):
        kind().decode(body, HoldsExact)


@dataclass
class Strand:
    next: Strand | None = None


@pydantic.dataclasses.dataclass
class Rope:
    first: Strand | None = None

    @pydantic.field_validator("first", mode="wrap")
    @classmethod
    def lengthen(cls, value, handler):
        made = None
        for _ in range(3000):
            made = Strand(made)
        return made


@dataclass
class HoldsRope:
    held: Rope


def test_what_a_validator_links_too_deeply_to_follow_is_still_built():
    built = StdlibAdapter().decode(b'{"held": {"first": {}}}', HoldsRope)
    assert type(built.held.first) is Strand


@pydantic.dataclasses.dataclass
class TextOr:
    on:     date | str               = ""
    at:     datetime | str           = ""
    id:     UUID | str               = ""
    cost:   Decimal | str            = ""
    listed: list[UUID] | list[str]   = field(default_factory=list)
    any:    Any                      = None


@dataclass
class HoldsTextOr:
    held: TextOr


NUMBERED = "12345678-1234-5678-1234-567812345678"


@each_standard_walk
@pytest.mark.parametrize("name, text, expected", [
    ("on", "2026-01-02", date(2026, 1, 2)),
    ("at", "2026-01-02T03:04:05", datetime(2026, 1, 2, 3, 4, 5)),
    ("id", NUMBERED, UUID(NUMBERED)),
    ("cost", "1.50", Decimal("1.50")),
    ("listed", [NUMBERED], [UUID(NUMBERED)]),
    ("on", "soon", "soon"),
])
def test_a_held_pydantic_dataclass_reads_text_as_the_type_beside_str(
    kind, name, text, expected,
):
    value   = {"held": {name: text}}
    adapter = kind()
    for built in (
        adapter.decode(json.dumps(value).encode(), HoldsTextOr),
        adapter.convert(value, HoldsTextOr),
    ):
        held = getattr(built.held, name)
        assert (type(held), held) == (type(expected), expected)


@each_standard_walk
@pytest.mark.parametrize("value", [
    {1: "a", "1": "b"}, (1, 2), [(1,)], Shouted("x"), Counter("a"),
    date(2026, 1, 2), "\ud800",
], ids=ascii)
def test_what_json_would_change_reaches_a_held_pydantic_dataclass_as_it_is(
    kind, value,
):
    held = kind().convert({"held": {"any": value}}, HoldsTextOr).held.any
    assert (type(held), held) == (type(value), value)


@pydantic.dataclasses.dataclass(
    config=pydantic.ConfigDict(arbitrary_types_allowed=True),
)
class Measured:
    parts: Sized


@dataclass
class HoldsMeasured:
    held: Measured


@each_standard_walk
def test_a_class_pydantic_cannot_check_from_json_is_still_read(kind):
    adapter = kind()
    assert adapter.decode(b'{"held": {"parts": [1]}}', HoldsMeasured).held.parts == [1]
    with pytest.raises(ResponseValidationError):
        adapter.decode(b'{"held": {"parts": 5}}', HoldsMeasured)


@dataclass(frozen=True)
class Signpost(Generic[Held]):           # noqa: UP046  # As above.
    url: str


NOWHERE = Signpost("")


def point_by_url(value: Any) -> Any:
    return Reference[Weighed](value["url"])


@dataclass
class Recounted(Generic[Held]):           # noqa: UP046  # As above.
    total: str

    def __post_init__(self):
        self.total = int(self.total)


@pydantic.dataclasses.dataclass
class Signposts:
    first:   Signpost[Priced]         = NOWHERE
    second:  Signpost[Weighed]        = pydantic.Field(NOWHERE)
    counted: Recounted[Priced] | None = None
    chosen:  Annotated[
        Reference[Priced] | Reference[Weighed], pydantic.PlainValidator(point_by_url),
    ] | None = None


def read_signposts(value):
    [built] = StdlibAdapter().convert([value], list[Signposts])
    return built


def test_a_default_two_fields_share_is_not_named_for_either():
    built = read_signposts({})
    assert built.first is built.second is NOWHERE
    with pytest.raises(DefinitionError):
        type_argument(NOWHERE, Signpost)


def test_a_generic_a_validator_named_keeps_that_name():
    held = read_signposts({"chosen": LINK}).chosen
    assert type_argument(held, Reference) is Weighed


def test_a_generic_that_changed_its_own_field_is_still_named():
    held = read_signposts({"counted": {"total": "3"}}).counted
    assert held.total == 3
    assert type_argument(held, Recounted) is Priced


def test_a_program_that_keeps_making_pydantic_dataclasses_does_not_keep_them():
    adapter = StdlibAdapter()
    made    = []
    for _ in range(1_100):
        kind = with_field("a", int)
        adapter.convert({"a": 1}, kind)
        made.append(weakref.ref(kind))
        del kind
    gc.collect()
    assert sum(ref() is not None for ref in made) < 1_100


def with_field(name, declared):
    plain = type("Made", (), {"__annotations__": {name: declared}})
    return pydantic.dataclasses.dataclass(plain)


def test_a_value_a_held_pydantic_dataclass_refuses_says_where():
    with pytest.raises(ResponseValidationError, match=r"\$\.held: SentByAlias"):
        StdlibAdapter().convert({"held": {"cardName": 5}}, HoldsAliases)
    with pytest.raises(ResponseValidationError, match=r"\$\.held: expected an object"):
        StdlibAdapter().convert({"held": 5}, HoldsAliases)


@each_standard_walk
def test_a_held_pydantic_dataclass_whose_code_fails_is_an_encoding_error(kind):
    with pytest.raises(RequestEncodingError) as told:
        kind().encode(Holder(LabelledData()))
    assert isinstance(told.value.__cause__.__cause__, NameError)


def test_a_registry_finds_a_generic_pydantic_dataclass():
    adapter = AdapterRegistry()
    built   = adapter.decode(b'{"heldItem": "1"}', AliasedBox[int])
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


@dataclass
class NoSuchName:
    title: "json.Missing"


class BadHook:
    @classmethod
    def __get_pydantic_core_schema__(cls, source, handler):
        return {}["amount"]


@pytest.mark.parametrize("target, error", [
    (NoSuchName, AttributeError),
    (Mistyped, SyntaxError),
    (BadHook, KeyError),
])
def test_any_error_while_pydantic_builds_a_type_is_a_definition_error(
    target, error,
):
    adapter = PydanticAdapter()
    with pytest.raises(DefinitionError, match=target.__name__) as told:
        adapter.decode(b'{"title": "Dune"}', target)
    assert isinstance(told.value.__cause__, error)
    with pytest.raises(DefinitionError, match=target.__name__) as told:
        adapter.convert({"title": "Dune"}, target)
    assert isinstance(told.value.__cause__, error)


class Trimmed(pydantic.BaseModel):
    name: str

    @pydantic.field_validator("name", mode="before")
    @classmethod
    def trim(cls, value):
        return value.strip()


class Tinted(pydantic.BaseModel):
    tint: AnyCase


@dataclass
class Costed:
    amount: str

    def __post_init__(self):
        Decimal(self.amount)


@pytest.mark.parametrize("body, target, error", [
    (b'{"name": null}', Trimmed, AttributeError),
    # Pydantic 2.7 to 2.13 reports a failing `_missing_` as its own error.
    (b'{"tint": null}', Tinted, (AttributeError, pydantic.ValidationError)),
    (b'{"tint": 3}', dict[str, Renamed], (KeyError, pydantic.ValidationError)),
    (b'{"tint": []}', dict[str, Renamed], (TypeError, pydantic.ValidationError)),
    (b'{"amount": "n/a"}', Costed, ArithmeticError),
])
def test_an_ordinary_error_from_a_pydantic_models_code_is_a_validation_error(
    body, target, error,
):
    adapter = PydanticAdapter()
    with pytest.raises(ResponseValidationError) as told:
        adapter.decode(body, target)
    assert isinstance(told.value.__cause__, error)
    with pytest.raises(ResponseValidationError) as told:
        adapter.convert(json.loads(body), target)
    assert isinstance(told.value.__cause__, error)


@dataclass
class WithRebuildField:
    model_rebuild: int = 0


@dataclass
class WithRebuildMethod:
    @classmethod
    def model_rebuild(cls, **kwargs: object) -> None:
        raise AssertionError("only Pydantic rebuilds its models")


@pytest.mark.parametrize("target", [WithRebuildField, WithRebuildMethod])
def test_pydantic_leaves_unrelated_rebuild_names_alone(target: type) -> None:
    adapter = PydanticAdapter()
    assert adapter.decode(b"{}", target) == target()
    assert adapter.convert({}, target) == target()


class OwnRebuildMethod(pydantic.BaseModel):
    faces: int

    def model_rebuild(self):
        raise AssertionError("not Pydantic's own")


class OwnRebuildClassMethod(pydantic.BaseModel):
    faces: int

    @classmethod
    def model_rebuild(cls):
        raise AssertionError("not Pydantic's own")


class OwnRebuildDeferred(OwnRebuildClassMethod):
    model_config = pydantic.ConfigDict(defer_build=True)


class OwnRebuildValue(pydantic.BaseModel):
    faces: int


# Set here, as Pydantic 2.4.2 refuses the name in the class body.
OwnRebuildValue.model_rebuild = 3


@pytest.mark.parametrize("target", [
    OwnRebuildMethod, OwnRebuildClassMethod, OwnRebuildDeferred, OwnRebuildValue,
])
def test_a_models_own_model_rebuild_is_never_called(target):
    adapter = PydanticAdapter()
    assert adapter.decode(b'{"faces": 1}', target).faces == 1
    assert adapter.convert({"faces": 1}, target).faces == 1


class Deferred(pydantic.BaseModel):
    model_config = pydantic.ConfigDict(defer_build=True)

    total: BadHook


@pytest.mark.parametrize("target", [Deferred, list[Deferred]])
def test_an_error_in_a_build_pydantic_put_off_is_a_definition_error(target):
    adapter = PydanticAdapter()
    for _ in range(2):
        with pytest.raises(DefinitionError) as told:
            adapter.decode(b'{"total": 1}', target)
        assert isinstance(told.value.__cause__, KeyError)
        with pytest.raises(DefinitionError) as told:
            adapter.convert({"total": 1}, target)
        assert isinstance(told.value.__cause__, KeyError)


def test_a_class_defined_after_the_first_response_is_built_then(monkeypatch):
    class Waiting(pydantic.BaseModel):
        total: "LateTotal"  # noqa: F821 -- defined below

    class WaitingBadly(pydantic.BaseModel):
        total: "LateHook"  # noqa: F821 -- defined below

    adapter = PydanticAdapter()
    for target in (Waiting, WaitingBadly):
        with pytest.raises(DefinitionError):
            adapter.decode(b'{"total": 1}', target)

    monkeypatch.setitem(globals(), "LateTotal", int)
    monkeypatch.setitem(globals(), "LateHook", BadHook)
    assert adapter.decode(b'{"total": 1}', Waiting).total == 1
    with pytest.raises(DefinitionError) as told:
        adapter.decode(b'{"total": 1}', WaitingBadly)
    assert isinstance(told.value.__cause__, KeyError)


class Tallied:
    BUILT: list[Any] = []

    @classmethod
    def __get_pydantic_core_schema__(cls, source, handler):
        cls.BUILT.append(source)
        return handler(int)


class DeferredWell(pydantic.BaseModel):
    model_config = pydantic.ConfigDict(defer_build=True)

    total: Tallied


def test_a_build_pydantic_put_off_is_done_once():
    adapter = PydanticAdapter()
    assert adapter.decode(b'{"total": 1}', DeferredWell).total == 1
    built = len(Tallied.BUILT)
    assert adapter.convert({"total": 2}, DeferredWell).total == 2
    with pytest.raises(ResponseValidationError):
        adapter.decode(b'{"total": "x"}', DeferredWell)
    assert len(Tallied.BUILT) == built


def test_bad_text_in_a_top_level_json_is_not_a_bad_body():
    with pytest.raises(ResponseValidationError):
        PydanticAdapter().decode(b'"{bad"', pydantic.Json)
    with pytest.raises(ResponseDecodingError):
        PydanticAdapter().decode(bytearray(b"{bad"), pydantic.Json)


def test_an_enum_given_a_list_nested_too_deeply_is_a_validation_error():
    deep: list[Any] = []
    for _ in range(100_000):
        deep = [deep]
    with pytest.raises(ResponseValidationError):
        PydanticAdapter().convert(deep, Size)


def test_pydantic_builds_one_validator_per_type():
    adapter = PydanticAdapter()
    assert adapter.adapter_for(list[int]) is adapter.adapter_for(list[int])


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


class Labelled(pydantic.BaseModel):
    name: str | None = None

    @pydantic.computed_field
    @property
    def label(self) -> str:
        return self.name.upper()


class Money:
    @classmethod
    def __get_pydantic_core_schema__(cls, source, handler):
        return {}["amount"]


class Bill(pydantic.BaseModel):
    model_config = pydantic.ConfigDict(defer_build=True)

    total: Money


class Misspelt(pydantic.BaseModel):
    text: "Txet"  # noqa: F821 -- the missing name is the test


@pydantic.dataclasses.dataclass
class LabelledData:
    @pydantic.computed_field
    @property
    def label(self) -> str:
        return undefined  # noqa: F821 -- the missing name is the test


class Unwritable(pydantic.BaseModel):
    @pydantic.computed_field
    @property
    def total(self) -> int:
        raise RuntimeError("boom")


class OwnDump(pydantic.BaseModel):
    def model_dump(self, **options):
        raise RuntimeError("boom")


@pytest.mark.parametrize("body, error", [
    (Unwritable(), RuntimeError),
    (OwnDump(), RuntimeError),
    (Labelled(), AttributeError),
    ([Labelled()], AttributeError),
    (Bill.model_construct(total=1), KeyError),
    (Misspelt.model_construct(text="x"), Exception),
    (LabelledData(), NameError),
])
def test_a_body_whose_pydantic_code_fails_is_an_encoding_error(body, error):
    with pytest.raises(RequestEncodingError) as told:
        PydanticAdapter().encode(body)
    assert isinstance(told.value.__cause__, error)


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


class Unfilled(Listed): ...


@dataclass
class DotMixed(DotList, Unfilled): ...


type Tree  = dict[str, Tree] | list[Tree] | int
type Left  = Dot | list[Right]
type Right = Dot | list[Left]


@pytest.mark.parametrize("kind", [DotList, DotPage, DotMixed])
def test_a_dataclass_fills_the_generic_one_it_extends(kind):
    built = StdlibAdapter().decode(b'{"items": [{"id": 1}]}', kind)
    assert built == kind([Dot(1)])


@pytest.mark.parametrize("target", [Tree, Left])
def test_a_registry_opens_a_recursive_alias_once(target):
    value = AdapterRegistry().decode(b"[[1]]" if target is Tree else b"[]", target)
    assert value == ([[1]] if target is Tree else [])


type Itself     = Itself
type Ping       = Pong
type Pong       = Ping
type Growing[T] = Growing[list[T]]
type Same[T]    = T


@pytest.mark.parametrize("target", [Itself, Ping, Growing[int]])
def test_an_alias_that_only_leads_to_aliases_is_a_definition_error(target):
    raised = []

    def attempt():
        try:
            open_alias(target)
        except DefinitionError as exc:
            raised.append(str(exc))

    # In a thread, so that opening it for ever fails the test.
    worker = Thread(target=attempt, daemon=True)
    worker.start()
    worker.join(5)
    assert len(raised) == 1 and "names no type" in raised[0]


def test_an_alias_opened_twice_is_not_going_round():
    assert open_alias(Same[Same[int]]) is int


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


def test_a_written_argument_beats_the_parameters_default():
    class DatedPage(Page[date]): ...

    assert type_arguments(DatedPage, Page) == {Kept: date}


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


@pytest.mark.parametrize("sent, error", [
    ("n/a", ArithmeticError), (None, AttributeError), ("7", KeyError),
])
def test_any_ordinary_error_from_post_init_is_a_validation_error(sent, error):
    @dataclass
    class Priced:
        amount: str

        def __post_init__(self):
            {"1": 1}[str(Decimal(self.amount.strip()))]

    with pytest.raises(ResponseValidationError, match="Priced refused") as told:
        StdlibAdapter().convert({"amount": sent}, Priced)
    assert isinstance(told.value.__cause__.__cause__, error)
    assert StdlibAdapter().convert({"amount": sent}, Priced | dict) == {
        "amount": sent,
    }


class Ranked(list[str]):
    def __init__(self, items: Iterable[str] = ()) -> None:
        super().__init__(items)
        self.ranks = [{"gold": 1}[item] for item in self]


@pytest.mark.parametrize("value, target, error", [
    (None, AnyCase, AttributeError),
    ("tin", Renamed, KeyError),
    ({"tin": 1}, dict[Renamed, int], KeyError),
    (["tin"], Ranked, KeyError),
])
def test_an_ordinary_error_from_an_enum_or_a_collection_is_a_validation_error(
    value, target, error,
):
    with pytest.raises(ResponseValidationError) as told:
        StdlibAdapter().convert(value, target)
    assert isinstance(told.value.__cause__.__cause__, error)


@pytest.mark.parametrize("target", [AnyCase, Renamed])
def test_a_union_goes_on_past_an_enum_whose_code_raises(target):
    assert StdlibAdapter().convert({"id": 1}, target | Dot) == Dot(1)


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


Echoed  = typing_extensions.TypeVar("Echoed", default=First)
Texted  = typing_extensions.TypeVar("Texted", default="Dot")
Unfound = typing_extensions.TypeVar("Unfound", default="Nowhere")  # noqa: F821


@dataclass
class Wrote(Generic[First, Echoed]):  # noqa: UP046
    sent: First
    kept: Echoed


@dataclass
class TextPage(Generic[Texted]):  # noqa: UP046
    items: list[Texted]


@dataclass
class TextPageOn(TextPage): ...


class TextDict(TypedDict, Generic[Texted]):
    item: Texted


class TextDictOn(TextDict):
    total: int


class EchoDict(TypedDict, Generic[First, Echoed]):
    sent: First
    kept: Echoed


class EchoDictOn(EchoDict[Dot]): ...


TextItems = typing_extensions.TypeAliasType(
    "TextItems", list[Texted], type_params=(Texted,),
)
EchoPair  = typing_extensions.TypeAliasType(
    "EchoPair", tuple[First, Echoed], type_params=(First, Echoed),
)


@pytest.mark.parametrize("value, target, expected", [
    ({"sent": {"id": 1}, "kept": {"id": 2}}, Wrote[Dot], Wrote(Dot(1), Dot(2))),
    ({"items": [{"id": 1}]}, TextPage, TextPage([Dot(1)])),
    ({"items": [{"id": 1}]}, TextPageOn, TextPageOn([Dot(1)])),
    ({"item": {"id": 1}}, TextDict, {"item": Dot(1)}),
    ({"item": {"id": 1}, "total": 1}, TextDictOn, {"item": Dot(1), "total": 1}),
    (
        {"sent": {"id": 1}, "kept": {"id": 2}}, EchoDictOn,
        {"sent": Dot(1), "kept": Dot(2)},
    ),
    ([{"id": 1}], TextItems, [Dot(1)]),
    ([{"id": 1}, {"id": 2}], EchoPair[Dot], (Dot(1), Dot(2))),
])
def test_a_default_naming_a_type_or_a_parameter_is_built(value, target, expected):
    assert StdlibAdapter().convert(value, target) == expected


@dataclass
class Spare(Generic[First, Unfound]):  # noqa: UP046
    item: First


@dataclass
class SpareDot(Spare[Dot]): ...


@dataclass
class Needed(Generic[Unfound]):  # noqa: UP046
    item: Unfound


@dataclass
class NeededOn(Needed): ...


Through = typing_extensions.TypeVar("Through", default=list[Unfound])


@dataclass
class NeededThrough(Generic[Unfound, Through]):  # noqa: UP046
    item: Through


@pytest.mark.parametrize("target", [Spare[Dot], SpareDot])
def test_a_default_no_field_uses_may_name_nothing(target):
    built = StdlibAdapter().convert({"item": {"id": 1}}, target)
    assert built.item == Dot(1)


@pytest.mark.parametrize("target", [Needed, NeededOn, NeededThrough])
def test_a_needed_default_that_names_nothing_is_a_definition_error(target):
    with pytest.raises(DefinitionError, match="default of Unfound cannot be"):
        StdlibAdapter().convert({"item": {"id": 1}}, target)


def test_a_text_default_naming_a_parameter_is_built(unreadable):
    names = unreadable | {"Dot": Dot}
    exec(  # noqa: S102 -- fixed text
        "@dataclass\n"
        "class LT[A, B = 'list[A]']:\n    item: B\n"
        "@dataclass\n"
        "class LTS(LT[Dot]): ...",
        names,
    )
    for target in (names["LTS"], names["LT"][Dot]):
        built = StdlibAdapter().convert({"item": [{"id": 1}]}, target)
        assert built.item == [Dot(1)]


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
class Settled[T]:
    item: Final[T]


@dataclass
class SettledDot(Settled[Dot]): ...


@dataclass
class DatedRow[T]:
    cells: tuple[date, *tuple[T, ...]]


@dataclass
class DatedRowDot(DatedRow[Dot]): ...


@pytest.mark.parametrize("target", [Settled[Dot], SettledDot])
def test_a_final_field_of_a_generic_model_is_filled(target):
    built = StdlibAdapter().convert({"item": {"id": 1}}, target)
    assert built.item == Dot(1)


@pytest.mark.parametrize("target", [DatedRow[Dot], DatedRowDot])
def test_an_open_ended_tuple_of_a_generic_model_is_filled(target):
    built = StdlibAdapter().convert(
        {"cells": ["2026-01-02", {"id": 1}, {"id": 2}]}, target,
    )
    assert built.cells == (date(2026, 1, 2), Dot(1), Dot(2))


def test_a_starred_tuple_keeps_its_star_when_filled():
    [parameter] = DatedRow.__type_params__
    filled      = fill_parameters(
        tuple[date, *tuple[parameter, ...]], {parameter: int},
    )
    assert filled == tuple[date, Unpack[tuple[int, ...]]]


def mounted_bare(mode, component, *arguments):
    """Return a client with `component` mounted, given any `arguments`."""
    def c(self): ...

    named = component[arguments] if arguments else component

    c.__annotations__ = {"return": named}

    transport = mode.mock(routes=[Route.json("GET", "/r/1", {"id": 1})])
    return mode.library(transport, c=mount()(c))


def record_classes(mode, parameter):
    """Return a component, and a generic subclass, whose model is open."""
    base = Resource if mode is BLOCKING else AsyncResource

    class Records(base, Generic[parameter]):
        PATH = "/r"

        def one(self): ...

        one.__annotations__ = {"return": parameter}

        one = operation("GET", "/1")(one)

    class Narrowed(Records[parameter], Generic[parameter]): ...

    return Records, Narrowed


@dataclass
class OtherDot:
    id: int


@pytest.mark.parametrize("parameter", [Kept, Texted])
def test_a_component_mounted_bare_answers_with_its_default_model(
    mode, parameter,
):
    for component in record_classes(mode, parameter):
        bare = mounted_bare(mode, component)
        assert mode.run(lambda: bare.c.one()) == Dot(1)  # noqa: B023
        named = mounted_bare(mode, component, OtherDot)
        assert mode.run(lambda: named.c.one()) == OtherDot(1)  # noqa: B023


@pytest.mark.parametrize("parameter", [First, Unfound])
def test_a_component_mounted_bare_with_no_default_to_read_is_refused(
    mode, parameter,
):
    for component in record_classes(mode, parameter):
        api = mounted_bare(mode, component)
        with pytest.raises(DefinitionError, match="does not fill"):
            mode.run(lambda: api.c.one())  # noqa: B023


@dataclass
class PlainLink(Generic[Kept]):  # noqa: UP046
    url: str = ""


@dataclass(slots=True)
class SlottedLink(Generic[Kept]):  # noqa: UP046
    url: str = ""


@dataclass(frozen=True)
class FrozenLink(Generic[Kept]):  # noqa: UP046
    url: str = ""


class StructLink(msgspec.Struct, Generic[Kept]):
    url: str = ""


@pytest.mark.parametrize("value", [
    PlainLink(),
    SlottedLink[int](),
    FrozenLink[int](),
    StructLink[int](),
    PydanticAdapter().convert({}, PlainLink[int]),
    MsgspecAdapter().convert({}, PlainLink[int]),
])
def test_a_default_does_not_stand_in_for_an_argument_that_was_lost(value):
    with pytest.raises(DefinitionError, match="does not say what fills"):
        type_argument(value, type(value))


@dataclass
class TwoCells(Row[int, Dot]): ...


@dataclass
class TextCells(Row[int, "Dot"]): ...


@pytest.mark.parametrize("kind", [TwoCells, TextCells])
def test_a_variadic_base_takes_all_its_arguments(kind):
    built = StdlibAdapter().convert({"cells": [1, {"id": 1}]}, kind)
    assert built.cells == (1, Dot(1))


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


@pytest.mark.parametrize("target", [
    tuple[()],
    typing.Tuple[()],  # typing: ignore[typing-generic] -- another object
])
def test_a_tuple_of_no_members_takes_only_an_empty_list(target):
    adapter = StdlibAdapter()
    assert adapter.convert([], target) == ()
    assert adapter.convert([1], target | list[int]) == [1]
    with pytest.raises(ResponseValidationError, match="expected 0 item"):
        adapter.convert([1], target)


@pytest.mark.parametrize("target", [
    tuple, typing.Tuple, tuple[int, ...], tuple[*tuple[int, ...]],
])
def test_a_tuple_of_no_set_length_takes_any_number_of_items(target):
    assert StdlibAdapter().convert([1, 2], target) == (1, 2)
    assert StdlibAdapter().convert([], target) == ()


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


class LinkedRest[U, *Us](Linked[*Us]): ...


@pytest.mark.parametrize("value", [
    Linked(),
    Linked[()](),
    LinkedOn(),
    LinkedRest(),
    Linked[*tuple[int, ...]](),
    Linked[Unpack[tuple[int, ...]]](),
])
def test_a_variadic_given_no_one_type_is_refused(value):
    with pytest.raises(DefinitionError, match="does not say what fills"):
        type_argument(value, Linked)


@runtime_checkable
class HasName(Protocol):
    name: str


class Named:
    name = "x"


@pytest.mark.parametrize("target", [HasName, HasName | None])
def test_a_protocol_with_a_data_member_takes_what_satisfies_it(target):
    value = Named()
    assert StdlibAdapter().convert(value, target) is value


class Unchecked(Protocol):
    name: str


@pytest.mark.parametrize("value, target", [
    ({"id": 1}, Unchecked),
    ({"id": 1}, Unchecked | None),
    ({"id": 1}, Unchecked | Dot),
    ([{"id": 1}], list[Unchecked]),
])
def test_a_protocol_python_cannot_check_is_a_definition_error(value, target):
    with pytest.raises(DefinitionError, match="what satisfies Unchecked"):
        StdlibAdapter().convert(value, target)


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


# ── Promises Of The Standard Walk ────────────────────────────────────────────

@dataclass
class Numbered:
    id: int


@dataclass
class Paired:
    a: int
    b: int


class Wrapped(TypedDict):
    n: Numbered


@pytest.mark.parametrize("value, target, expected", [
    (3, float | str, 3),
    ({"id": 1}, dict[str, Any] | Numbered, {"id": 1}),
    ("10:30", time, time(10, 30)),
])
def test_the_standard_walk_keeps_what_it_promises(value, target, expected):
    built = StdlibAdapter().convert(value, target)
    assert built == expected
    assert type(built) is type(expected)


@pytest.mark.parametrize("value, target", [
    ([1, "a", None, {"b": [2]}], list[Any]),
    ((1, 2), list),
    ([1, "not a number"], list[int]),
    ({"a": 1, "b": [2]}, dict[str, Any]),
    ({"a": "not a number"}, dict[str, float]),
    ([], list[str]),
    ({}, dict[str, Any]),
])
def test_items_that_need_no_building_are_copied_at_once(value, target, monkeypatch):
    seen  = []
    build = structure.build_value

    def spy(item, *rest):
        seen.append(item)
        return build(item, *rest)

    monkeypatch.setattr(structure, "build_value", spy)
    made  = structure.build_value(value, target)
    items = made.values() if isinstance(made, dict) else made
    given = value.values() if isinstance(value, dict) else value

    assert made == (value if isinstance(value, dict) else list(value))
    assert made is not value
    assert all(item is old for item, old in zip(items, given, strict=True))
    assert len(seen) == 1


def test_the_fields_of_a_listed_dataclass_are_read_once(monkeypatch):
    @dataclass
    class Link[T]:
        name: str
        to:   T
        note: str = field(default="none", metadata={"alias": "Note"})

    seen = []
    read = structure.member_types

    def spy(target, kind):
        seen.append(kind)
        return read(target, kind)

    monkeypatch.setattr(structure, "member_types", spy)
    rows = [
        {"name": "a", "to": "2025-01-02"},
        {"Note": 5, "to": "2025-01-03", "name": "b", "extra": 1},
    ]
    for target in (list[Link[date]], tuple[Link[date], ...]):
        seen.clear()
        made = StdlibAdapter().convert(rows, target)
        assert list(made) == [
            Link("a", date(2025, 1, 2)), Link("b", date(2025, 1, 3), 5),
        ]
        assert all(link.__orig_class__ == Link[date] for link in made)
        assert seen == [Link]

    seen.clear()
    assert StdlibAdapter().convert([], list[Link[date]]) == []
    assert seen == []


@pytest.mark.parametrize("rows, message", [
    ([{"a": 1, "b": 2}, {"a": 1}], "$[1]: Paired is missing b"),
    ([{"a": 1, "b": 2}, None], "$[1]: expected an object"),
    ([None, {"a": 1}], "$[0]: expected an object"),
])
def test_a_later_row_that_does_not_fit_is_named(rows, message):
    with pytest.raises(ResponseValidationError, match=re.escape(message)):
        StdlibAdapter().convert(rows, list[Paired])


def test_a_row_its_class_refuses_is_named_and_built_once():
    made = []

    @dataclass
    class Positive:
        n: int

        def __post_init__(self):
            made.append(self.n)
            if self.n < 0:
                raise ValueError("below zero")

    with pytest.raises(ResponseValidationError, match=r"\$\[1\]: Positive refused"):
        StdlibAdapter().convert([{"n": 1}, {"n": -1}], list[Positive])
    assert made == [1, -1]


def test_a_list_with_its_own_iteration_is_read_through_it():
    class Doubled(list):
        def __iter__(self):
            return (item * 2 for item in list.__iter__(self))

    class Renamed(dict):
        def items(self):
            return [("x", 1)]

    assert StdlibAdapter().convert(Doubled([1, 2]), list[int]) == [2, 4]
    assert StdlibAdapter().convert(Renamed(a=1), dict[str, Any]) == {"x": 1}


@pytest.mark.parametrize("value, target, message", [
    ([{"id": 1}, 2], list[Numbered], "$[1]: expected an object"),
    ({"n": 1}, Wrapped, "$.n: expected an object"),
    ({}, Paired, "missing a, b"),
])
def test_a_refusal_says_where_and_what_is_missing(value, target, message):
    with pytest.raises(ResponseValidationError, match=re.escape(message)):
        StdlibAdapter().convert(value, target)


# ── Model code that raises RuntimeError ──────────────────────────────────────

def raise_runtime_error(*args):
    raise RuntimeError("boom")


def raise_not_implemented(*args):
    raise NotImplementedError("later")


@dataclass
class FailingData:
    x: int

    __post_init__ = raise_runtime_error


class FailingStruct(msgspec.Struct):
    x: int

    __post_init__ = raise_runtime_error


class FailingModel(pydantic.BaseModel):
    x: int

    @pydantic.field_validator("x")
    @classmethod
    def check(cls, value):
        raise RuntimeError("boom")


class FailingEnum(Enum):
    ONE = 1

    @classmethod
    def _missing_(cls, value):
        raise RuntimeError("boom")


class FailingList(list):
    __init__ = raise_runtime_error


@dataclass
class Fallback:
    x: int


@pytest.mark.parametrize("adapter, target, body", [
    (StdlibAdapter, FailingData, {"x": 1}),
    (StdlibAdapter, dict[str, FailingData], {"a": {"x": 1}}),
    (StdlibAdapter, FailingEnum, 3),
    (StdlibAdapter, FailingList, [1]),
    (PydanticAdapter, FailingData, {"x": 1}),
    (PydanticAdapter, FailingModel, {"x": 1}),
    (MsgspecAdapter, FailingData, {"x": 1}),
    (MsgspecAdapter, FailingStruct, {"x": 1}),
])
def test_a_runtime_error_from_a_models_code_is_a_validation_error(
    adapter, target, body,
):
    with pytest.raises(ResponseValidationError, match="boom"):
        adapter().decode(json.dumps(body).encode(), target)
    with pytest.raises(ResponseValidationError, match="boom"):
        adapter().convert(body, target)


def test_a_member_whose_code_raises_leaves_the_union_to_the_next():
    made = StdlibAdapter().convert({"x": 1}, FailingData | Fallback)
    assert made == Fallback(1)


@pytest.mark.parametrize("adapter", [StdlibAdapter, PydanticAdapter])
def test_a_models_own_not_implemented_error_is_left_as_it_is(adapter):
    kind = dataclass(type("Later", (), {
        "__annotations__": {"x": int}, "__post_init__": raise_not_implemented,
    }))
    with pytest.raises(NotImplementedError, match="later"):
        adapter().decode(b'{"x": 1}', kind)
    with pytest.raises(NotImplementedError, match="later"):
        adapter().convert({"x": 1}, kind)


# Pydantic 2.4.2 reads no parameters written in brackets in a dataclass.
DataT = TypeVar("DataT")  # typing: ignore[module-typevar] -- as above
KeyT  = TypeVar("KeyT")   # typing: ignore[module-typevar] -- as above


@pydantic.dataclasses.dataclass
class Keyed(Generic[DataT, KeyT]):
    data: DataT
    key:  KeyT


@pydantic.dataclasses.dataclass
class HoldsKeyed:
    pair: Keyed[Any, str] | Keyed[Any, int]


@pytest.mark.parametrize("data", [[1], {"a": 1}, "text"])
def test_a_union_member_is_named_past_an_untyped_argument(data):
    made = StdlibAdapter().convert({"pair": {"data": data, "key": 2}}, HoldsKeyed)
    assert made.pair.__orig_class__ == Keyed[Any, int]


@dataclass
class Cells[*Ts]:
    cells: tuple[*Ts]


@dataclass
class NoCells(Cells[()]):
    """Says that it has none."""


@dataclass
class PassedOn[*Ts](Cells[*Ts]):
    """Leaves its own open."""


class CellsDict[*Ts](TypedDict):
    cells: tuple[*Ts]


@dataclass
class HoldsNone:
    row: Cells[()]


@pytest.mark.parametrize("target", [Cells[()], NoCells, PassedOn[()], CellsDict[()]])
def test_a_variadic_model_named_with_no_types_takes_no_items(target):
    adapter = StdlibAdapter()
    made    = adapter.convert({"cells": []}, target)
    assert (made["cells"] if isinstance(made, dict) else made.cells) == ()
    with pytest.raises(ResponseValidationError, match=r"expected 0 item\(s\)"):
        adapter.convert({"cells": [1]}, target)


def test_a_field_naming_a_variadic_model_with_no_types_takes_no_items():
    with pytest.raises(ResponseValidationError, match=r"expected 0 item\(s\)"):
        StdlibAdapter().convert({"row": {"cells": [1]}}, HoldsNone)


@pytest.mark.parametrize("target", [Cells, PassedOn, CellsDict])
def test_a_bare_variadic_model_takes_any_items(target):
    made = StdlibAdapter().convert({"cells": [1, "a"]}, target)
    assert (made["cells"] if isinstance(made, dict) else made.cells) == (1, "a")


class LinkOf[T]: ...
class RowOf[*Ts](LinkOf[tuple[*Ts]]): ...
class RowsOf[*Ts](RowOf[*Ts]): ...
class DeepOf[*Ts](LinkOf[dict[str, list[tuple[int, *Ts]]]]): ...


@pytest.mark.parametrize("value", [RowOf(), RowsOf(), DeepOf()])
def test_a_variadic_left_open_inside_a_type_is_refused(value):
    with pytest.raises(DefinitionError, match="does not say what fills LinkOf"):
        type_argument(value, LinkOf)


@pytest.mark.parametrize("value, target", [
    (RowOf[int, str](), tuple[int, str]),
    (RowsOf[int](), tuple[int]),
    (DeepOf[str](), dict[str, list[tuple[int, str]]]),
    (LinkOf[RowOf](), RowOf),
    (LinkOf[list[RowOf]](), list[RowOf]),
])
def test_a_variadic_that_is_filled_or_bare_is_kept(value, target):
    assert type_argument(value, LinkOf) == target
