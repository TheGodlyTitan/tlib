"""What a term renders to, and what a query refuses.

Offline, no key, no storage. Two mistakes are what this suite exists to
catch, and both of them bill: a field the API cannot read, which it
ignores and serves at full price, and a value from another game's
enum, which every enum being a `StrEnum` makes invisible to any
comparison of values.

The canonical-order test is the third: two equal queries built in
different orders have to render to one string, or an identical search
pays twice for want of a shared cache key.

The nested sub-model spelling is in test_terms.py, and what a search
hands back in test_results.py.
"""
from __future__ import annotations
from datetime import date
from enum import Enum, StrEnum

import pytest

from scrydex.errors import QueryError
from scrydex.query.lucene import (
    REFUSED,
    to_q,
)
from scrydex.query.group import Group
from scrydex.query.op import LOCAL_ONLY, Op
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
    before,
    after,
    exact,
    gte,
    lte,
    gt,
    lt,
)
from scrydex.mtg import Rarity as MTGRarity
from scrydex.pokemon import (
    PokemonCard,
    Supertype,
    Subtype,
    Rarity,
)


class Sets(StrEnum):
    """A caller's own names for the expansions."""

    BASE = "base1"


class Name(Enum):
    """A caller's own enum, whose members are not text themselves."""

    CHARIZARD = "Charizard"


def q(**params) -> str:
    """Render the supplied field conditions as a Pokemon card query."""
    return SearchQuery(PokemonCard, params).to_q()


# What each helper renders to


@pytest.mark.parametrize("term, rendered", [
    ("Charizard",                   "name:Charizard"),
    (startswith("Char"),            "name:Char*"),
    (endswith("zard"),              "name:*zard"),
    (contains("riza"),              "name:*riza*"),
    (gt(5),                         "name:{5 TO *}"),
    (gte(5),                        "name:[5 TO *]"),
    (lt(5),                         "name:{* TO 5}"),
    (lte(5),                        "name:[* TO 5]"),
    (between(5, 20),                "name:[5 TO 20]"),
    (after(date(2026, 1, 1)),       "name:{2026-01-01 TO *}"),
    (before(date(2026, 1, 1)),      "name:{* TO 2026-01-01}"),
    (exists(),                      "name:*"),
    (missing(),                     "-name:*"),
])
def test_a_helper_renders_to_its_documented_form(term, rendered):
    """Check each helper's Lucene spelling."""
    assert q(name=term) == rendered


def test_an_enum_renders_exact_and_a_string_renders_loose():
    # 44 of Pokemon's 59 rarities hold the word "Rare", so the loose
    # form is a different question from the one an enum member asks.
    """Check exact enum rendering and loose string rendering."""
    assert q(rarity=Rarity.RARE) == "!rarity:Rare"
    assert q(rarity="Rare") == "rarity:Rare"


def test_an_enum_that_is_not_text_renders_its_value():
    """Send what a member holds rather than its name."""
    assert q(name=Name.CHARIZARD) == "!name:Charizard"


# docs/api-endpoints.md records which forms the API refuses.


@pytest.mark.parametrize("term", [
    any_of("a", "b"),
    any_of(Subtype.BASIC, Subtype.STAGE_1),
    none_of("a", "b"),
    none_of(Subtype.BASIC),
    has_all("a", "b"),
])
def test_a_form_the_api_refuses_is_not_rendered(term):
    """Require local-only terms to raise before rendering."""
    with pytest.raises(QueryError) as caught:
        q(subtypes=term)

    assert caught.value.field == "subtypes"
    assert caught.value.value == term.values


def test_exact_renders_the_marked_and_quoted_form():
    """Require exact terms to render with a marker and quotes."""
    assert q(**{"expansion.id": exact("base1")}) == '!expansion.id:"base1"'


def test_exact_compiles_to_an_equality_rather_than_a_like():
    """Check that exact matching binds a value without LIKE."""
    where, binds = SearchQuery(
        PokemonCard, {"expansion.id": exact("base1")},
    ).to_sql()
    assert "LIKE" not in where
    assert binds == ["base1"]


def test_a_dotted_path_resolves_through_a_sub_model():
    """Resolve a dotted path through a sub-model."""
    assert q(**{"expansion.id": "base1"}) == "expansion.id:base1"


def test_a_bare_string_on_expansion_id_warns_and_still_works(caplog):
    # Scope only reads exact and any_of on expansion.id.
    """Warn on loose expansion matching while preserving the query."""
    with caplog.at_level("WARNING", logger="scrydex.query.build"):
        rendered = q(**{"expansion.id": "base1"})

    assert rendered == "expansion.id:base1"
    assert "exact('base1')" in caplog.text


def test_the_exact_spelling_of_expansion_id_does_not_warn(caplog):
    """Check that exact expansion IDs produce no warning."""
    with caplog.at_level("WARNING", logger="scrydex.query.build"):
        q(**{"expansion.id": exact("base1")})

    assert caplog.records == []


def test_a_bare_string_on_another_field_does_not_warn(caplog):
    """Keep the warning to the field that decides routing."""
    with caplog.at_level("WARNING", logger="scrydex.query.build"):
        q(name="Charizard", id="base1")

    assert caplog.records == []


def test_an_enum_member_on_expansion_id_does_not_warn(caplog):
    """Say nothing of a member, which already matches exactly."""
    with caplog.at_level("WARNING", logger="scrydex.query.build"):
        rendered = q(**{"expansion.id": Sets.BASE})

    assert rendered == "!expansion.id:base1"
    assert caplog.records == []


def test_a_path_through_a_list_of_sub_models_resolves():
    """Resolve a dotted path through a list of sub-models."""
    assert q(**{"attacks.name": contains("Fire")}) == "attacks.name:*Fire*"


# Quoting


def test_whitespace_is_quoted_and_a_single_token_is_not():
    """Quote phrases and leave simple tokens bare."""
    assert q(name="Charizard ex") == 'name:"Charizard ex"'
    assert q(name="Charizard") == "name:Charizard"


def test_a_quote_in_a_value_is_escaped():
    """Escape quotes inside a value."""
    assert q(name='say "hi"') == 'name:"say \\"hi\\""'


def test_a_wildcard_is_left_bare_outside_the_quotes():
    """Keep the prefix wildcard outside the quoted phrase."""
    assert q(name=startswith("Stage 1")) == 'name:"Stage 1"*'


# The syntax interprets metacharacters outside quotes.


@pytest.mark.parametrize("value", [
    "+plus", "-Charizard", "a&&b", "a||b", "no!", "(Brave)", "{a}", "[a]",
    "a^b", "a~b", "Pikachu*", "a?b", "a:b", "a/b",
])
def test_a_metacharacter_in_a_value_is_quoted_rather_than_read(value):
    """Quote Lucene metacharacters in literal values."""
    assert q(name=value) == f'name:"{value}"'


def test_a_backslash_in_a_value_is_escaped_inside_the_quotes():
    """Escape backslashes inside a quoted value."""
    assert q(name="a\\b") == 'name:"a\\\\b"'


def test_a_metacharacter_value_still_takes_the_wildcard_outside():
    # The helper's own wildcard is appended outside the quotes, so
    # `startswith` is still a prefix search and not a literal asterisk.
    """Append the wildcard outside a quoted literal."""
    assert q(name=startswith("Pikachu*")) == 'name:"Pikachu*"*'


def test_a_non_ascii_value_survives_intact():
    """Preserve non-ASCII text in the rendered value."""
    assert q(supertype=Supertype.POKEMON) == "!supertype:Pokémon"


# Canonical order


def test_two_equal_queries_built_in_different_orders_render_identically():
    """Render equivalent field orders identically in both backends."""
    first  = SearchQuery(PokemonCard, {"name": "x", "rarity": Rarity.RARE})
    second = SearchQuery(PokemonCard, {"rarity": Rarity.RARE, "name": "x"})
    assert first.to_q() == second.to_q()
    assert first.to_sql() == second.to_sql()


# What is refused, before anything is sent


def test_an_unknown_field_is_refused_with_a_suggestion():
    """Report a suggested field for an unknown name."""
    with pytest.raises(QueryError) as caught:
        q(nmae="Charizard")

    assert caught.value.field == "nmae"
    assert "name" in caught.value.suggestions
    assert "name" in str(caught.value)


def test_a_foreign_enum_member_is_refused_by_type_and_not_by_value():
    # The two members compare equal, so only the type tells them apart.
    """Reject a foreign enum member even when its value compares equal."""
    assert MTGRarity.COMMON == Rarity.COMMON

    with pytest.raises(QueryError) as caught:
        q(rarity=MTGRarity.COMMON)

    assert caught.value.value is MTGRarity.COMMON


def test_a_foreign_enum_inside_a_collection_is_refused_too():
    """Reject a foreign enum member anywhere in a collection term."""
    with pytest.raises(QueryError) as caught:
        SearchQuery(
            PokemonCard, {"subtypes": any_of(Subtype.BASIC, MTGRarity.COMMON)},
        )

    assert caught.value.value is MTGRarity.COMMON


def test_a_query_with_no_conditions_is_refused():
    """Reject queries without conditions."""
    with pytest.raises(QueryError, match="no conditions"):
        SearchQuery(PokemonCard, {})


@pytest.mark.parametrize("value", [None, exact(None), gt(None), between(1, None)])
def test_none_as_a_value_is_refused_rather_than_rendered(value):
    # `printed_total=None` reads as "where printed_total is null" and is
    # neither renderer's answer to it: `q` spelt the literal
    # `printed_total:None`, which the API ignores and bills in full, and
    # the SQL bound None to `= ?`, which no row satisfies. One call, two
    # different wrong answers, one of them paid for.
    """Reject None as an operand before rendering."""
    with pytest.raises(QueryError, match="missing") as caught:
        q(name=value)

    assert caught.value.field == "name"


def test_missing_is_what_none_was_reaching_for():
    """Render missing fields as absence checks in both backends."""
    assert q(name=missing()) == "-name:*"
    where, binds = SearchQuery(PokemonCard, {"name": missing()}).to_sql()
    assert "IS NULL" in where
    assert binds == []


def test_a_path_through_a_scalar_is_refused():
    """Reject dotted paths that traverse a scalar field."""
    with pytest.raises(QueryError, match="no sub-fields"):
        q(**{"name.sub": "x"})


def test_a_string_on_an_enum_field_is_allowed():
    # The loose form is a search a caller legitimately wants, and the
    # model is the field register rather than a type oracle.
    """Allow a loose string on an enum field."""
    assert q(rarity="Rare") == "rarity:Rare"


def test_a_range_on_a_string_typed_field_is_allowed():
    # `PokemonCard.hp` is `str | None` because the API sends "130".
    """Render a range on a string-typed field."""
    assert q(hp=gte(100)) == "hp:[100 TO *]"


# There is no boolean combination. A search names its fields, which
# is an AND, and a query object is not something a caller holds -- so
# there is nothing to combine and no cross-field `OR` or `NOT`.
# Single-field alternation and negation are `any_of` and `none_of`,
# both local-only and both tested above.


@pytest.mark.parametrize("query, expected", [
    (SearchQuery(PokemonCard, {"name": "a"}), False),
    (SearchQuery(PokemonCard, {"subtypes": any_of("a", "b")}), True),
    (SearchQuery(PokemonCard, {"subtypes": none_of("a")}), True),
    (SearchQuery(PokemonCard, {"subtypes": has_all("a", "b")}), True),
    (SearchQuery(PokemonCard, {"name": "a", "hp": gte(1)}), False),
    (
        SearchQuery(PokemonCard, {"name": "a", "subtypes": any_of("x")}),
        True,
    ),
])
def test_local_only_answers_for_every_form_the_api_refuses(query, expected):
    """Classify conditions by whether the API can render them."""
    assert query.local_only() is expected


@pytest.mark.parametrize("term", [
    any_of("a", "b"),
    none_of("a"),
    has_all("a", "b"),
    contains("a"),
])
def test_repr_never_raises(term):
    """Show a query the API has no form for by its SQL."""
    query = SearchQuery(PokemonCard, {"name": term})

    assert repr(query).startswith("SearchQuery[PokemonCard](")
    assert "name" in repr(query)


def test_repr_shows_what_would_be_sent():
    """Show a query the API can answer as the API reads it."""
    shown = repr(SearchQuery(PokemonCard, {"name": "Char", "hp": gte(5)}))

    assert shown == "SearchQuery[PokemonCard]('hp:[5 TO *] name:Char')"


@pytest.mark.parametrize("term", [any_of(), none_of(), has_all()])
def test_a_collection_term_with_no_values_is_refused(term):
    """Refuse what would compile to a statement SQLite cannot read."""
    with pytest.raises(QueryError, match="at least one value"):
        SearchQuery(PokemonCard, {"subtypes": term})


def test_local_only_and_the_renderers_refusals_are_the_same_set():
    # Two lists of the same three forms would drift. `search` reads one
    # and `to_q` raises on the other, so a form in either alone is
    # either a query refused where it could have been answered or one
    # sent to a renderer that answers nothing.
    """Keep routing and renderer refusals in sync."""
    assert LOCAL_ONLY == set(REFUSED)


def test_an_and_nested_in_an_and_renders_flat():
    # Keyword queries only create flat groups, so construct a nested group.
    """Render nested AND groups without parentheses."""
    inner = SearchQuery(PokemonCard, {"name": "a", "hp": "10"})._tree
    outer = SearchQuery(PokemonCard, {"rarity": Rarity.RARE})._tree

    flat = to_q(Group(Op.AND, (inner, outer)))
    assert flat == "!rarity:Rare hp:10 name:a"


def test_the_query_object_combines_with_nothing():
    """Keep boolean combinators off the query object."""
    query = SearchQuery(PokemonCard, {"name": "a"})
    for gone in ("__and__", "__or__", "__invert__", "also", "either", "unless"):
        assert not hasattr(query, gone)
