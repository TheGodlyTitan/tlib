"""The ``WHERE`` fragment that makes a row missing an include absent.

`includes_filter` builds SQL by interpolation, and a cards read
concatenates it. Its behaviour was reachable only through a resource,
so the three column names -- which are what a row written before the
SDK asked for an include is compared against -- were asserted nowhere.

Asserted twice over: as text, and executed against stdlib `sqlite3`.
The second is the one that earns its place, because a column renamed in
the schema and not here still passes a string comparison.

Offline, no key.
"""
from __future__ import annotations
import sqlite3

import pytest

from scrydex.storage.repositories.includes import includes_filter


BITS = (
    ("pop_reports",   " AND includes_pop_report = 1"),
    ("raw_prices",    " AND includes_raw_prices = 1"),
    ("graded_prices", " AND includes_graded_prices = 1"),
)

IDS = [name for name, _ in BITS]


def ids_returned(fragment, **carried):
    """The row ids a ``SELECT`` carrying `fragment` returns.

    One throwaway in-memory database per call, holding a single row 0
    that carries the bits named `True` and no others.
    """
    # " AND includes_raw_prices = 1" -> "includes_raw_prices", so the
    # table is built from the same names the fragment compares.
    columns = [fragment.split()[1] for _, fragment in BITS]

    with sqlite3.connect(":memory:") as conn:
        conn.execute(
            "CREATE TABLE cards (id INTEGER, "
            + ", ".join(f"{column} INTEGER" for column in columns)
            + ")",
        )
        conn.execute(
            "INSERT INTO cards VALUES (0, ?, ?, ?)",
            [int(carried.get(name, False)) for name, _ in BITS],
        )
        found = conn.execute(
            "SELECT id FROM cards WHERE 1 = 1" + fragment,
        ).fetchall()

    return [id for (id,) in found]


# The fragment as text


def test_asking_for_no_include_filters_nothing():
    """Return an empty SQL fragment when no include is required."""
    assert includes_filter() == ""


@pytest.mark.parametrize("name, fragment", BITS, ids=IDS)
def test_each_include_narrows_the_read_to_its_own_column(name, fragment):
    """Require the matching column for each requested include."""
    assert includes_filter(**{name: True}) == fragment


def test_all_three_includes_are_joined_into_one_fragment():
    """Combine the three include conditions in one SQL fragment."""
    expected = "".join(fragment for _, fragment in BITS)

    assert includes_filter(True, True, True) == expected


# The fragment as SQL


def test_a_row_carrying_the_requested_include_is_returned():
    """Select the row when it carries the requested include."""
    fragment = includes_filter(raw_prices=True)

    assert ids_returned(fragment, raw_prices=True) == [0]


def test_a_row_missing_the_requested_include_is_filtered_out():
    """Exclude the row when it lacks the requested include."""
    fragment = includes_filter(pop_reports=True)

    # A row written before the SDK asked for them carries 0, so it
    # reads as absent and the `get` wanting it falls through to the API.
    assert ids_returned(fragment, raw_prices=True) == []


def test_one_missing_include_filters_a_row_carrying_the_other_two():
    """Require every requested include when selecting a row."""
    fragment = includes_filter(True, True, True)

    assert ids_returned(fragment, pop_reports=True, raw_prices=True) == []
