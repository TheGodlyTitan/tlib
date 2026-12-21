from __future__ import annotations
from typing import TYPE_CHECKING

import pytest

from lib.enums import CardRarity

from pools import (
    PoolDefinition,
    PoolReporter,
    WalkResult,
    PrintRate,
    SetRate,
)
# Rows and the table renderer are report internals — reached through the
# subpackage rather than widened into the package's public surface.
from pools.reports import (
    render_table,
    format_odds,
    PrintRateRow,
    SetRateRow,
)

if TYPE_CHECKING:
    from pools import RateWalker


# ── Odds formatting ───────────────────────────────────────────────────────────

@pytest.mark.parametrize(
    ("rate", "expected"),
    [
        (1.0,      "1 in 1.00"),
        (0.5,      "1 in 2.00"),
        (0.25,     "1 in 4.00"),
        (0.0001,   "1 in 10,000.00"),
        (0.000012, "1 in 83,333.33"),
    ],
)
def test_odds_read_as_one_in_n(rate: float, expected: str) -> None:
    assert format_odds(rate) == expected


@pytest.mark.parametrize("rate", [0.0, -0.5])
def test_impossible_odds_read_as_never(rate: float) -> None:
    # There is no denominator for a print that cannot come up.
    assert format_odds(rate) == "never"


# ── Tables ────────────────────────────────────────────────────────────────────

def test_a_table_pads_every_column_to_its_widest_value() -> None:
    table = render_table(
        ("ID", "Name"), [["a", "Bulbasaur"], ["bb", "Pikachu"]],
    )

    assert table.splitlines() == [
        "ID | Name     ",
        "---+----------",
        "a  | Bulbasaur",
        "bb | Pikachu  ",
    ]


def test_a_table_can_right_align_a_column() -> None:
    # v1 left-aligned everything, so a column of odds never lined up.
    rows = [["a", "1 in 4.00"], ["b", "1 in 10.00"]]

    ragged  = render_table(("Name", "Odds"), rows)
    aligned = render_table(("Name", "Odds"), rows, (False, True))

    assert "1 in 4.00 " in ragged
    assert " 1 in 4.00" in aligned


def test_a_row_of_the_wrong_width_is_rejected() -> None:
    with pytest.raises(ValueError, match="expected 2"):
        render_table(("A", "B"), [["1"]])


def test_alignments_of_the_wrong_width_are_rejected() -> None:
    with pytest.raises(ValueError, match="expected 2"):
        render_table(("A", "B"), [["1", "2"]], (True,))


# ── Rows ──────────────────────────────────────────────────────────────────────
#
# Headers live on the row class beside `formatted`. v1 kept them at the
# reporter's call site, and they drifted: the prints table shipped with
# "Rarity" as two different columns and the sets table with "Series" as
# two, and neither said which columns were odds.

@pytest.mark.parametrize("row_type", [PrintRateRow, SetRateRow])
def test_a_rows_headers_are_unique(row_type: type) -> None:
    assert len(set(row_type.HEADERS)) == len(row_type.HEADERS)


@pytest.mark.parametrize("row_type", [PrintRateRow, SetRateRow])
def test_a_rows_alignments_cover_its_headers(row_type: type) -> None:
    assert len(row_type.ALIGNS) == len(row_type.HEADERS)


def test_a_print_rate_row_renders_under_its_own_headers() -> None:
    rate = PrintRate(
        print_id     = "core-2a",
        card_id      = "core-2",
        name         = "Bulbasaur [Holofoil]",
        rarity       = CardRarity.TCG_COMMON,
        set_id       = "set_core",
        expansion_id = "e_main",
        series_id    = "s_main",
        card_rate    = 0.25,
        rarity_rate  = 0.1875,
        set_rate     = 0.15,
        global_rate  = 0.084375,
    )

    row = PrintRateRow.of(rate)

    assert len(row.formatted()) == len(PrintRateRow.HEADERS)
    assert row.formatted() == [
        "core-2a", "Common", "Bulbasaur [Holofoil]",
        "1 in 4.00", "1 in 5.33", "1 in 6.67", "1 in 11.85",
    ]


def test_a_set_rate_row_renders_under_its_own_headers() -> None:
    rate = SetRate(
        set_id         = "set_core",
        expansion_id   = "e_main",
        series_id      = "s_main",
        name           = "Core",
        expansion_rate = 0.75,
        series_rate    = 0.75,
        global_rate    = 0.5625,
    )

    row = SetRateRow.of(rate, 4)

    assert len(row.formatted()) == len(SetRateRow.HEADERS)
    assert row.formatted() == [
        "set_core", "s_main", "Core",
        "1 in 1.33", "1 in 1.33", "1 in 1.78", "4",
    ]


# ── The reporter ──────────────────────────────────────────────────────────────

@pytest.fixture
def reporter() -> PoolReporter:
    """
    A reporter. v2 took a `ReportsConfig` to find an output directory; the
    tables are returned as text now, so it holds nothing.
    """
    return PoolReporter()


async def test_a_report_lists_every_eligible_print(
    reporter: PoolReporter, walker: RateWalker,
) -> None:
    defn = PoolDefinition(id="pool", include={"set_ids": ["set_core"]})

    report = reporter.generate(defn, walker.walk(defn))

    assert report.print_count == 4
    assert "Bulbasaur [Holofoil]" in report.prints
    assert "Charizard" not in report.prints


async def test_a_report_omits_sets_that_contributed_nothing(
    reporter: PoolReporter, walker: RateWalker,
) -> None:
    # set_holo is walked — its rate is real — but every print under it was
    # excluded, so listing it would imply the pool can draw from it.
    defn = PoolDefinition(id="pool", exclude={"set_ids": ["set_holo"]})

    report = reporter.generate(defn, walker.walk(defn))

    assert report.set_count == 2
    assert "set_core" in report.sets
    assert "set_holo" not in report.sets


async def test_a_report_counts_the_prints_in_each_set(
    reporter: PoolReporter, walker: RateWalker,
) -> None:
    defn = PoolDefinition(id="pool")

    report = reporter.generate(defn, walker.walk(defn))
    core = next(
        row for row in report.sets.splitlines() if row.startswith("set_core")
    )

    assert core.split("|")[-1].strip() == "4"


def test_an_empty_report_still_renders_both_tables(
    reporter: PoolReporter,
) -> None:
    report = reporter.generate(PoolDefinition(id="empty"), WalkResult())

    # Headers only — an empty table is a clearer answer than no table.
    assert report.print_count == 0
    assert report.set_count == 0
    assert report.prints.startswith("Print ID")
    assert report.sets.startswith("Set ID")
