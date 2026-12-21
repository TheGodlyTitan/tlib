"""
`RowSelect`'s four shared behaviours, and `LabelledSelect` over them.

Nine selects used to carry their own copy of the lookup from a
submitted value back to the row it stood for, each written against
whichever field it had used as the option value. They now inherit one,
so what each subclass still owns is `_option` and nothing else — and
these pin the part they stopped owning.

The forged-value case is the one worth the most: the payload Discord
returns is whatever the client submitted, and the per-select
`next(...)` these replaced raised `StopIteration` on a value it had
never offered.

`ui.Select.values` is populated from that payload, so these set
`_values` directly, the way the settings suite does.

No real `IconRegistry`: a select needs an emoji lookup to return some
string, and icon loading is `bot.icons`' own behaviour.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass
from enum import StrEnum

from discord import SelectOption

from bot.ui import (
    MAX_SELECT_OPTIONS,
    LabelledSelect,
    RowSelect,
)

if TYPE_CHECKING:
    from typing import Any


class FakeIcons:
    def get_ui(self, name: str) -> str:
        return f":{name}:"


class FakeResponse:
    """Records whether the interaction was acknowledged and nothing more."""

    def __init__(self) -> None:
        self.deferred = False

    async def defer(self) -> None:
        self.deferred = True


class FakeInteraction:
    def __init__(self) -> None:
        self.response = FakeResponse()


@dataclass(frozen=True)
class Row:
    id:   str
    name: str


class Section(StrEnum):
    """A stand-in for the admin panel's option enums, with their shape."""

    FIRST  = "first"
    SECOND = "second"

    @property
    def label(self) -> str:
        return self.value.title()

    @property
    def summary(self) -> str:
        return f"the {self.value} one"

    @property
    def icon(self) -> str:
        return self.value


class RowsSelect(RowSelect[Row]):
    PLACEHOLDER = "Pick a row..."

    def _option(self, row: Row, /) -> SelectOption:
        return SelectOption(label=row.name, value=row.id)


class EmptyableSelect(RowsSelect):
    EMPTY_LABEL = "Nothing to pick"


ICONS = FakeIcons()


def build(cls: type, rows: list[Any], recorder: list) -> Any:
    async def on_click(interaction, row) -> None:
        recorder.append(row)

    return cls(icons=ICONS, rows=rows, on_click=on_click)


# ── Resolving a pick ──────────────────────────────────────────────────────────

async def test_a_picked_value_resolves_to_the_row_it_stood_for() -> None:
    rows   = [Row("a", "Alpha"), Row("b", "Beta")]
    picked = []
    select = build(RowsSelect, rows, picked)

    select._values = ["b"]
    await select.callback(FakeInteraction())

    assert picked == [rows[1]]


async def test_a_value_that_was_never_offered_is_dropped_not_raised() -> None:
    """
    A client may submit any value. The select that was rendered is the
    only authority on what it offered, so anything else leaves the page
    alone rather than failing the interaction.
    """
    picked      = []
    select      = build(RowsSelect, [Row("a", "Alpha")], picked)
    interaction = FakeInteraction()

    select._values = ["forged"]
    await select.callback(interaction)

    assert picked == []
    assert interaction.response.deferred


async def test_submitting_nothing_is_dropped_not_raised() -> None:
    picked      = []
    select      = build(RowsSelect, [Row("a", "Alpha")], picked)
    interaction = FakeInteraction()

    select._values = []
    await select.callback(interaction)

    assert picked == []
    assert interaction.response.deferred


# ── Options ───────────────────────────────────────────────────────────────────

def test_the_options_are_clamped_to_discords_limit() -> None:
    rows   = [Row(str(n), f"Row {n}") for n in range(MAX_SELECT_OPTIONS + 10)]
    select = build(RowsSelect, rows, [])

    assert len(select.options) == MAX_SELECT_OPTIONS


def test_a_subclass_naming_an_empty_label_renders_it_disabled() -> None:
    select = build(EmptyableSelect, [], [])

    assert select.disabled
    assert [option.label for option in select.options] == ["Nothing to pick"]


def test_a_subclass_naming_no_empty_label_offers_nothing_instead() -> None:
    select = build(RowsSelect, [], [])

    assert not select.disabled
    assert select.options == []


def test_the_placeholder_falls_back_to_the_class_default() -> None:
    assert build(RowsSelect, [], []).placeholder == "Pick a row..."


def test_a_given_placeholder_wins_over_the_class_default() -> None:
    select = RowsSelect(
        icons       = ICONS,
        rows        = [],
        on_click    = None,
        placeholder = "Pick something else...",
    )

    assert select.placeholder == "Pick something else..."


# ── Labelled options ──────────────────────────────────────────────────────────

def test_a_labelled_member_describes_its_own_option() -> None:
    select = build(LabelledSelect, list(Section), [])
    first  = select.options[0]

    assert first.label       == "First"
    assert first.value       == "first"
    assert first.description == "the first one"
    assert str(first.emoji)  == ":first:"


def test_only_the_current_labelled_member_is_the_default() -> None:
    select = LabelledSelect(
        icons    = ICONS,
        rows     = list(Section),
        on_click = None,
        current  = Section.SECOND,
    )

    assert [option.default for option in select.options] == [False, True]


async def test_a_labelled_pick_resolves_to_the_member() -> None:
    picked = []
    select = build(LabelledSelect, list(Section), picked)

    select._values = ["second"]
    await select.callback(FakeInteraction())

    assert picked == [Section.SECOND]
