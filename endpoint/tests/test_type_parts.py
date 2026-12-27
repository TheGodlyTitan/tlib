"""Covers the rarer shapes a type takes when a response is built from it."""
from __future__ import annotations
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from types import SimpleNamespace
from typing import (
    Annotated, Any, Generic, Literal, NewType, TypedDict, TypeVar, Unpack,
)

import pytest

from endpoint import DefinitionError
from endpoint.adapters.fields import fill_type
from endpoint.adapters.generics import names_parameter
from endpoint.adapters.pydantic import finish_adapter
from endpoint.adapters.structure import (
    build_value,
    generic_parts,
    pydantic_keys,
    spread_members,
    wrong_tag,
)


T = TypeVar("T")  # typing: ignore[module-typevar] -- the old form is tested

type Bare     = T
type Loop     = list[Loop]
type Listed[ItemT] = list[ItemT]
type Lost     = Missing  # noqa: F821

UserId = NewType("UserId", int)


@dataclass
class Box(Generic[T]):
    item: T


@dataclass
class Tagged:
    kind: Literal["a"]
    lost: Missing  # noqa: F821


class Shelf(TypedDict):
    box: Box[int]


BOX = Box(1)


# ── Type parameters ──────────────────────────────────────────────────────────

def test_an_alias_of_a_parameter_nothing_fills_is_any():
    assert fill_type(Bare, {}) is Any
    assert fill_type(Bare, {T: int}) is int


@pytest.mark.parametrize("annotation, expected", [
    (Bare, True), (list[Bare], True), (Loop, False), (Listed, False),
    (Lost, False), (int, False), (Box, True), (Box[int], False),
])
def test_an_alias_names_only_the_parameters_it_can_be_read_to_hold(
    annotation, expected,
):
    assert names_parameter(annotation) is expected


def test_only_an_open_ended_tuple_inside_another_is_repeated():
    fixed = (int, Unpack[tuple[str, bytes]])
    assert spread_members(fixed, 5) == fixed
    ended = (int, Unpack[tuple[str, ...]])
    assert spread_members(ended, 3) == (int, str, str)
    assert spread_members(ended, 0) == (int,)


# ── Values ───────────────────────────────────────────────────────────────────

def test_a_target_that_is_no_class_takes_any_value():
    assert build_value("x", "not a type") == "x"


@pytest.mark.parametrize("value, target, expected", [
    (BOX,               Box[int],                   [(BOX, Box[int])]),
    (BOX,               Annotated[Box[int], "x"],   [(BOX, Box[int])]),
    ({"box": BOX},      Shelf,                      [(BOX, Box[int])]),
    ({"a": BOX},        Mapping[str, Box[int]],     [(BOX, Box[int])]),
    ([BOX],             list[Box[int]],             [(BOX, Box[int])]),
    ((BOX, "x"),        tuple[Box[int], str],       [(BOX, Box[int])]),
    ([BOX],             list,                       []),
    (BOX,               Box,                        []),
    ("a",               Literal["a"],               []),
    (1,                 UserId,                     []),
    (None,              None | Box[int],            []),
    (date(2026, 1, 1),  date,                       []),
    ("a",               Literal["b"],               None),
    ("a",               Box[int],                   None),
    ("a",               Shelf,                      None),
    ("a",               Mapping[str, int],          None),
    ("a",               list[str],                  None),
    ("a",               int | Box[int],             None),
    ([1],               date,                       None),
    (BOX,               date,                       None),
], ids=repr)
def test_a_value_gives_the_generic_dataclasses_it_holds(value, target, expected):
    assert generic_parts(value, target) == expected


@pytest.mark.parametrize("value, target", [
    (["x"],      list[Box[int]]),
    (("x",),     tuple[Box[int]]),
    ({"a": "x"}, dict[str, Box[int]]),
], ids=repr)
def test_a_part_that_does_not_fit_counts_only_where_all_must(value, target):
    assert generic_parts(value, target) == []
    assert generic_parts(value, target, exact=True) is None


def test_a_tuple_of_another_length_fits_only_loosely():
    assert generic_parts((1, 2), tuple[int]) == []
    assert generic_parts((1, 2), tuple[int], exact=True) is None


def test_a_dataclass_that_holds_itself_is_read_once():
    looped: Any = Box(None)
    looped.item = looped
    assert generic_parts(looped, Box[Any]) == [(looped, Box[Any])]
    assert generic_parts(looped, Box[Box[Any]]) == [(looped, Box[Box[Any]])]


@pytest.mark.parametrize("exact", [False, True])
@pytest.mark.parametrize("value", [[1], {"a": 1}, BOX, date(2020, 1, 1), None])
def test_any_value_fits_any(value, exact):
    assert generic_parts(value, Any, exact) == []
    assert generic_parts([value], list[Any], exact) == []


def test_a_tag_is_not_judged_where_the_types_cannot_be_read():
    assert wrong_tag({"kind": "b"}, Tagged, "$") is None
    with pytest.raises(DefinitionError):
        build_value({"kind": "b"}, Tagged)


# ── Pydantic ─────────────────────────────────────────────────────────────────

def test_the_keys_of_a_pydantic_dataclass_follow_its_aliases():
    from pydantic import AliasChoices, AliasPath, Field
    from pydantic.dataclasses import dataclass as validated

    @validated
    class Card:
        name:  str
        code:  str = Field(validation_alias=AliasChoices("code", "id"))
        place: str = Field(validation_alias=AliasPath("at", "x"))
        # Not Pydantic's own `Field`, whose `init` 2.4.2 does not have.
        made:  str = field(init=False, default="x")

    assert pydantic_keys(Card) == {"name", "code", "id", "at"}


def test_a_generated_alias_pydantic_did_not_keep_is_generated_again():
    @dataclass
    class Card:
        __pydantic_config__ = {"alias_generator": str.upper}
        name: str

    assert pydantic_keys(Card) == {"NAME"}


def test_an_adapter_that_puts_no_work_off_is_left_alone():
    adapter = SimpleNamespace()
    assert finish_adapter(adapter) is adapter
