"""How a value is read against its field's type, and what is refused."""
from __future__ import annotations
from datetime import date, datetime, timedelta
from decimal import Decimal
from enum import IntEnum, StrEnum

import pytest

from scrydex.errors import QueryError
from scrydex.gundam import GundamCard
from scrydex.lorcana import LorcanaCard
from scrydex.mtg import MTGCard
from scrydex.one_piece import OnePieceCard
from scrydex.pokemon import PokemonCard, Rarity
from scrydex.query import (
    SearchQuery,
    startswith,
    endswith,
    contains,
    between,
    none_of,
    has_all,
    missing,
    any_of,
    exists,
    exact,
    gte,
    lte,
    gt,
    lt,
)
from scrydex.riftbound import RiftboundCard


GAMES = (
    PokemonCard, LorcanaCard, MTGCard, GundamCard, OnePieceCard, RiftboundCard,
)

INJECTION = "1 TO *} OR name:{*"


class Level(IntEnum):
    """An enum whose values are numbers."""

    ONE = 1


class Text(StrEnum):
    """An enum whose values are text."""

    FIVE  = "5"
    EMPTY = ""


def query(field: str, term: object) -> SearchQuery[PokemonCard]:
    """Return a Pokemon card query on one field."""
    return SearchQuery(PokemonCard, {field: term})


# Values read as the field's type

@pytest.mark.parametrize("model", GAMES)
@pytest.mark.parametrize("field, written, same", [
    ("expansion.total", exact("130"), exact(130)),
    ("expansion.total", gte("1"), gte(1)),
    ("expansion.total", between("1", "+200"), between(1, 200)),
    ("expansion.total", any_of("1", "2"), any_of(1, 2)),
    (
        "expansion.release_date",
        exact("2025/11/14"),
        exact(date(2025, 11, 14)),
    ),
    (
        "expansion.release_date",
        gte(datetime(2025, 11, 14)),
        gte(date(2025, 11, 14)),
    ),
])
def test_text_is_read_as_the_type_of_the_field(model, field, written, same):
    """Render one question one way, whatever form its value came in."""
    first  = SearchQuery(model, {field: written})
    second = SearchQuery(model, {field: same})

    assert first.to_sql() == second.to_sql()
    assert first.mode_stable() and second.mode_stable()
    if not first.local_only():
        assert first.to_q() == second.to_q()


@pytest.mark.parametrize("text, value", [("true", True), ("false", False)])
def test_text_is_read_as_a_boolean(text, value):
    """Read the two words the API spells a boolean with."""
    written = query("expansion.is_online_only", exact(text))
    same    = query("expansion.is_online_only", exact(value))

    assert written.to_q() == f'!expansion.is_online_only:"{text}"'
    assert same.to_q() == written.to_q()
    assert same.to_sql() == written.to_sql()
    assert written.mode_stable() and same.mode_stable()


def test_a_boolean_asked_of_text_is_spelled_as_the_api_spells_one():
    """Send the word in lower case."""
    assert query("name", exact(True)).to_q() == '!name:"true"'


@pytest.mark.parametrize("field, term, stable", [
    ("name", exact("Charizard"), True),
    ("rarity", Rarity.RARE, True),
    ("rarity", exact("Rare"), True),
    ("rarity", missing(), True),
    ("evolves_from", exists(), True),
    ("expansion.logo", exact("https://images.scrydex.com/logo"), True),
    ("national_pokedex_numbers", exact("6"), True),
    ("name", exact("2025-11-14"), True),
    ("name", exact(""), False),
    ("name", "Charizard", False),
    # Text the API may order as text, and numbers it may match as text.
    ("hp", gte("9"), False),
    ("hp", gte(100), False),
    ("hp", exact(100), False),
    ("expansion.total", exact("many"), False),
    ("expansion.total", gte(date(2025, 1, 1)), False),
    ("expansion.is_online_only", exact(1), False),
    ("expansion.release_date", exact("2025-11"), False),
    ("expansion.release_date", gte(2025), False),
    ("expansion.release_date", gte(datetime(2025, 11, 14, 10)), False),
    # This SDK writes the field, so the API has none to search.
    ("fetched_at", gte(datetime(2025, 11, 14)), False),
    ("fetched_at", exists(), False),
    # Whether the API sees an object as present is not known.
    ("attacks", exists(), False),
    ("translation", missing(), False),
])
def test_a_term_is_stable_only_where_its_value_suits_the_field(
    field, term, stable,
):
    """Leave out what the API and the database could read differently."""
    assert query(field, term).mode_stable() is stable


# Range operands

@pytest.mark.parametrize("term", [
    gt(INJECTION), gte(INJECTION), lt(INJECTION), lte(INJECTION),
    between(1, INJECTION), between(INJECTION, 1),
    gt("Charizard"), gt(""), gt("*"), gt("TG01"), gt("1\n"), gt("1e5"),
    gt("2025-11"), gt("2025-13-01"), gt("2025-11/14"),
    gt("2025-11-14 TO *"), gt("٣"),
    gt(True), gt(Rarity.RARE), gt(Level.ONE), gt(Text.FIVE),
    gt(float("nan")), gt(float("inf")),
])
@pytest.mark.parametrize("field", ["hp", "name", "expansion.total"])
def test_a_range_takes_only_numbers_and_dates(field, term):
    """Refuse any bound that could be read as more than a bound."""
    with pytest.raises(QueryError) as caught:
        query(field, term)

    assert caught.value.field == field


@pytest.mark.parametrize("term, rendered", [
    (gte("100"), "hp:[100 TO *]"),
    (gte("-1.5"), "hp:[-1.5 TO *]"),
    (gt("2025/11/14"), "hp:{2025-11-14 TO *}"),
    (lt("2025-11-14T10:00:00Z"), "hp:{* TO 2025-11-14T10:00:00+00:00}"),
])
def test_a_number_or_date_written_as_text_is_a_range_operand(term, rendered):
    """Send a bound in one form."""
    assert query("hp", term).to_q() == rendered


# Values nothing can compare against

@pytest.mark.parametrize("value", [
    ["a"], ("a",), {"a"}, b"a", Decimal("1"), timedelta(1), object(),
    "a\0b", "\ud800", "\udfff",
    2**63, -(2**63) - 1, float("nan"), float("inf"),
], ids=repr)
@pytest.mark.parametrize(
    "wrap", [lambda v: v, exact, contains, any_of, none_of, has_all, gt],
    ids=["bare", "exact", "contains", "any_of", "none_of", "has_all", "gt"],
)
def test_a_value_neither_source_can_take_is_refused(wrap, value):
    """Refuse it when the query is made, whichever source it is for."""
    with pytest.raises(QueryError) as caught:
        query("number", wrap(value))

    assert caught.value.field == "number"
    assert caught.value.value is value


def test_a_term_is_not_a_value():
    """Refuse one term inside another."""
    with pytest.raises(QueryError, match="SearchTerm"):
        query("number", any_of(exact("a")))


@pytest.mark.parametrize("term", [
    exact("9" * 30), gte("9" * 30), gte("9" * 5000), gte("9" * 400 + ".5"),
])
def test_a_number_written_as_text_is_held_to_the_same_size(term):
    """Refuse text that reads as a number SQLite cannot hold."""
    with pytest.raises(QueryError):
        query("expansion.total", term)


def test_the_largest_integers_are_taken():
    """Accept both ends of what SQLite holds."""
    query("expansion.total", between(-(2**63), 2**63 - 1)).to_sql()


# Text that says nothing, and text that reads as syntax

@pytest.mark.parametrize("term", [
    "", startswith(""), endswith(""), contains(""),
    any_of("a", ""), none_of(""), contains(Text.EMPTY),
])
def test_loose_empty_text_is_refused(term):
    """Refuse what would match every record that has the field."""
    with pytest.raises(QueryError, match="exists"):
        query("name", term)


def test_exact_empty_text_is_quoted():
    """Keep the question of whether a field holds empty text."""
    assert query("name", exact("")).to_q() == '!name:""'
    assert query("name", Text.EMPTY).to_q() == '!name:""'


@pytest.mark.parametrize("value", [
    "OR", "AND", "NOT", "TO", ">5", "<5", "=x", "a=b", ">=5",
])
def test_text_that_reads_as_syntax_is_quoted(value):
    """Quote reserved words and comparison signs."""
    assert query("name", value).to_q() == f'name:"{value}"'


@pytest.mark.parametrize("value", ["ORB", "to", "Order", "TOAD"])
def test_a_word_that_only_resembles_a_reserved_one_stays_bare(value):
    """Leave other words as they were written."""
    assert query("name", value).to_q() == f"name:{value}"


@pytest.mark.parametrize("wrap", [
    str, startswith, endswith, contains, any_of, none_of,
])
def test_text_too_long_for_a_pattern_is_refused(wrap):
    """Count the bytes SQLite counts, escapes and wildcards included."""
    query("name", wrap("a" * 49_998)).to_sql()
    for value in ("a" * 49_999, "é" * 25_000, "%" * 25_000):
        with pytest.raises(QueryError, match="too long"):
            query("name", wrap(value))
