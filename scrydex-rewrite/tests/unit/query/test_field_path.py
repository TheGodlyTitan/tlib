"""Field paths through model shapes that no game sends yet."""
from __future__ import annotations
import json
import sqlite3

from pydantic import BaseModel
import pytest

from scrydex.errors import QueryError
from scrydex.query import SearchQuery, exact, gte
from scrydex.pokemon import PokemonCard


class Inner(BaseModel):
    """A sub-model with a list."""

    tags: list[str]


class Outer(BaseModel):
    """A model that reaches a list through one value."""

    inner: Inner
    mixed: int | str
    price: float


def matches(term: object, field: str, record: dict) -> bool:
    """Return whether a record matches one condition on `Outer`."""
    where, binds = SearchQuery(Outer, {field: term}).to_sql("data")
    conn         = sqlite3.connect(":memory:")
    try:
        found = conn.execute(
            f"SELECT 1 FROM (SELECT ? AS data) WHERE {where}",
            [json.dumps(record), *binds],
        ).fetchone()
    finally:
        conn.close()
    return found is not None


def test_the_column_is_read_as_it_is_spelled():
    """Read the payload named, where another table has one too."""
    where, binds = SearchQuery(Outer, {
        "mixed": exact("a"), "inner.tags": exact("b"),
    }).to_sql("entity.data")
    conn = sqlite3.connect(":memory:")
    try:
        assert conn.execute(
            f"SELECT 1 FROM (SELECT ? AS data) AS entity, "
            f"(SELECT '{{}}' AS data) AS other WHERE {where}",
            [json.dumps({"mixed": "a", "inner": {"tags": ["b"]}}), *binds],
        ).fetchone()
    finally:
        conn.close()


def test_a_path_crossing_two_lists_is_refused():
    """Refuse what neither source can look through."""
    with pytest.raises(QueryError, match="two lists") as caught:
        SearchQuery(PokemonCard, {"attacks.cost": exact("Fire")})

    assert caught.value.field == "attacks.cost"


def test_a_list_below_the_first_segment_is_searched():
    """Look through a list wherever the path meets it."""
    record = {"inner": {"tags": ["a", "b"]}}

    assert matches(exact("b"), "inner.tags", record)
    assert not matches(exact("c"), "inner.tags", record)


def test_a_fraction_is_a_number_too():
    """Read text as a number for a field of fractions."""
    asked = SearchQuery(Outer, {"price": exact("1.50")})

    assert asked.mode_stable()
    assert asked.to_q() == '!price:"1.5"'
    assert matches(exact("1.50"), "price", {"price": 1.5})


def test_a_field_of_two_types_takes_values_as_they_come():
    """Read text as text where the field may hold that or a number."""
    asked = SearchQuery(Outer, {"mixed": exact("5")})

    assert not asked.mode_stable()
    assert matches(exact("5"), "mixed", {"mixed": "5"})
    assert matches(gte(5), "mixed", {"mixed": 5})
