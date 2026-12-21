"""The ``WHERE`` fragment that makes a stored row expire.

`fresh_filter` builds SQL by interpolation, and every repository read
concatenates it. Its behaviour was reachable only through a TTL test on
a Pokemon repository, so the fragment itself -- the default TTL that
expires nothing, the column a coverage read names instead, the
lexicographic comparison the whole scheme rests on -- was asserted
nowhere.

Asserted twice over: as text, and executed against stdlib `sqlite3`.
The second is the one that earns its place, because a fragment that is
not valid SQL still passes a string comparison.

Offline, no key. The only clock is the SDK's own.
"""
from __future__ import annotations
from datetime import timedelta
import sqlite3
import math

from scrydex.storage.repositories.base import fresh_filter
from scrydex.utils import utcnow


HOUR = 3600


def ids_returned(fragment, *fetched_at):
    """Return the row IDs selected by the SQL fragment.

    One throwaway in-memory database per call, one row per timestamp
    given, numbered from zero in the order they were passed.
    """
    with sqlite3.connect(":memory:") as conn:
        conn.execute("CREATE TABLE cards (id INTEGER, fetched_at TEXT)")
        conn.executemany(
            "INSERT INTO cards VALUES (?, ?)",
            [(i, stamp.isoformat()) for i, stamp in enumerate(fetched_at)],
        )
        found = conn.execute(
            "SELECT id FROM cards WHERE 1 = 1" + fragment,
        ).fetchall()

    return [id for (id,) in found]


# The fragment as text


def test_an_infinite_ttl_filters_nothing():
    """Check that infinite TTL generates an empty filter."""
    # The default, and what keeps a filled database free: nothing
    # expires, so nothing is ever bought twice.
    assert fresh_filter(math.inf) == ""


def test_a_finite_ttl_compares_the_stamp_column():
    """Check that finite TTL generates a lower bound on fetched timestamps."""
    fragment = fresh_filter(HOUR)

    assert fragment.startswith(" AND fetched_at >= '")
    assert fragment.endswith("'")


def test_the_compared_column_is_the_one_the_caller_named():
    """Check that the cutoff uses the designated timestamp column."""
    # A coverage row records when the sweep behind it ran, as
    # `synced_at`, and is read with the same fragment.
    assert fresh_filter(HOUR, "synced_at").startswith(" AND synced_at >= '")


# The fragment as SQL


def test_a_row_younger_than_the_ttl_is_returned():
    """Check that SQLite returns a row whose timestamp is within its TTL."""
    fresh = utcnow() - timedelta(seconds=60)

    assert ids_returned(fresh_filter(HOUR), fresh) == [0]


def test_a_row_older_than_the_ttl_is_filtered_out():
    """Check that SQLite excludes a row whose timestamp exceeds its TTL."""
    stale = utcnow() - timedelta(seconds=2 * HOUR)

    # Absent, not old: the `get` that wanted it pays once to replace it.
    assert ids_returned(fresh_filter(HOUR), stale) == []


def test_an_infinite_ttl_returns_a_row_of_any_age():
    """Check that SQLite returns an old row when TTL is infinite."""
    ancient = utcnow() - timedelta(days=365)

    assert ids_returned(fresh_filter(math.inf), ancient) == [0]
