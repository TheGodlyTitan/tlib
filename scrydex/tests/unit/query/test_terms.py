"""Query conditions on nested model fields.

``{"expansion": {"id": exact("base1")}}`` and
``{"expansion.id": exact("base1")}`` are one query written two ways, so
they render identically; a misspelling inside the nest is refused the
same way a misspelled keyword is, and a nest deeper than the model
refuses rather than quietly matching a dict.

Offline, no key, no storage. What a term renders to is in
test_lucene.py.
"""
from __future__ import annotations

import pytest

from scrydex.pokemon import PokemonCard
from scrydex.errors import QueryError
from scrydex.query import (
    SearchQuery,
    exact,
)


NESTED = {"expansion": {"id": exact("base1")}}
DOTTED = {"expansion.id": exact("base1")}


def test_the_nested_and_dotted_spellings_render_identically():
    # The rendered query serves as a cache key.
    """Render nested and dotted paths identically."""
    nested = SearchQuery(PokemonCard, NESTED)
    dotted = SearchQuery(PokemonCard, DOTTED)

    assert nested.to_q() == dotted.to_q()
    assert nested.to_sql() == dotted.to_sql()
    assert repr(nested) == repr(dotted)


def test_the_nested_spelling_scopes_the_query():
    """Scope a nested expansion ID to a stable query."""
    assert SearchQuery(PokemonCard, NESTED).scope() == frozenset({"base1"})
    assert SearchQuery(PokemonCard, NESTED).mode_stable()


def test_the_nested_spelling_mixes_with_plain_keywords():
    """Combine nested and plain fields in one query."""
    query = SearchQuery(
        PokemonCard, {"name": "Charizard", "expansion": {"id": exact("base1")}},
    )
    assert query.scope() == frozenset({"base1"})
    assert "expansion.id" in query.to_q()
    assert "name" in query.to_q()


def test_a_misspelled_field_inside_the_nested_spelling_is_refused():
    """Report the full path and suggestion for a misspelled nested key."""
    with pytest.raises(QueryError) as caught:
        SearchQuery(PokemonCard, {"expansion": {"nmae": "base1"}})

    assert caught.value.field == "expansion.nmae"
    assert "name" in caught.value.suggestions


def test_an_empty_nested_mapping_is_refused():
    # It names no field, so it would AND to nothing and match the whole
    # collection -- which is what `get_all_cards` is for and is bought.
    """Reject a query whose only condition is an empty mapping."""
    with pytest.raises(QueryError, match="empty mapping"):
        SearchQuery(PokemonCard, {"expansion": {}})


def test_a_nest_deeper_than_the_model_refuses_rather_than_matching_a_dict():
    # Flattened at any depth rather than special-cased at one level: no
    # model in the package carries a traversable three-segment path, so
    # what this pins is that a deeper nest is *resolved* -- and refused
    # by `resolve` exactly as the dotted spelling is. A one-level
    # flatten would hand the inner mapping to `term()` instead and
    # build a silent exact match against a `dict`.
    """Require the same error for deeply nested and dotted paths."""
    deep = {"expansion": {"translation": {"ja": "foo"}}}

    with pytest.raises(QueryError) as caught:
        SearchQuery(PokemonCard, deep)

    assert caught.value.field == "expansion.translation.ja"

    with pytest.raises(QueryError) as same:
        SearchQuery(PokemonCard, {"expansion.translation.ja": "foo"})

    assert str(same.value) == str(caught.value)
