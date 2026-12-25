"""The parameter surface, held in step with the models it was written from.

One `TypedDict` per searchable model across six files -- the six cards,
the six expansions and the two games' sealed products -- and nothing
but this suite keeps them honest: a field added to a model without its
entry is a field a type checker will reject at the call site, and a
parameter absent from the model passes type checking but fails during
query construction.

Offline, no key.
"""
from __future__ import annotations

import pytest

from scrydex.errors import QueryError
from scrydex.query import SearchQuery

from scrydex.riftbound import (
    RiftboundExpansionParams,
    RiftboundCardParams,
    RiftboundExpansion,
    RiftboundCard,
)
from scrydex.one_piece import (
    OnePieceExpansionParams,
    OnePieceProductParams,
    OnePieceExpansion,
    OnePieceCardParams,
    OnePieceProduct,
    OnePieceCard,
)
from scrydex.lorcana import (
    LorcanaExpansionParams,
    LorcanaCardParams,
    LorcanaExpansion,
    LorcanaCard,
)
from scrydex.pokemon import (
    PokemonExpansionParams,
    PokemonProductParams,
    PokemonExpansion,
    PokemonCardParams,
    PokemonProduct,
    PokemonCard,
)
from scrydex.gundam import (
    GundamExpansionParams,
    GundamCardParams,
    GundamExpansion,
    GundamCard,
)
from scrydex.mtg import (
    MTGExpansionParams,
    MTGCardParams,
    MTGExpansion,
    MTGCard,
)

from scrydex.pokemon import Rarity as PokemonRarity
from scrydex.mtg import Rarity as MTGRarity


CARDS = [
    (PokemonCard,   PokemonCardParams),
    (MTGCard,       MTGCardParams),
    (LorcanaCard,   LorcanaCardParams),
    (GundamCard,    GundamCardParams),
    (OnePieceCard,  OnePieceCardParams),
    (RiftboundCard, RiftboundCardParams),
]

OTHERS = [
    (PokemonExpansion,   PokemonExpansionParams),
    (MTGExpansion,       MTGExpansionParams),
    (LorcanaExpansion,   LorcanaExpansionParams),
    (GundamExpansion,    GundamExpansionParams),
    (OnePieceExpansion,  OnePieceExpansionParams),
    (RiftboundExpansion, RiftboundExpansionParams),
    (PokemonProduct,     PokemonProductParams),
    (OnePieceProduct,    OnePieceProductParams),
]

PAIRS = CARDS + OTHERS

IDS      = [model.__name__ for model, _ in PAIRS]
CARD_IDS = [model.__name__ for model, _ in CARDS]


@pytest.mark.parametrize("model, params", PAIRS, ids=IDS)
def test_the_params_name_exactly_the_models_fields(model, params):
    """Require the parameter keys to match the model fields."""
    assert set(params.__annotations__) == set(model.model_fields)


@pytest.mark.parametrize("model, params", PAIRS, ids=IDS)
def test_every_params_entry_is_optional(model, params):
    # `total=False`: a query names the few fields it filters by.
    """Require every parameter entry to be optional."""
    assert params.__required_keys__ == frozenset()


@pytest.mark.parametrize("model, _", PAIRS, ids=IDS)
def test_query_builds_a_query_bound_to_its_own_model(model, _):
    """Keep each query bound to its supplied model."""
    query = SearchQuery(model, {"name": "x"})
    assert isinstance(query, SearchQuery)
    assert query.model is model


@pytest.mark.parametrize("model, _", PAIRS, ids=IDS)
def test_a_misspelled_field_raises_with_a_suggestion(model, _):
    """Suggest a matching field when a name is misspelled."""
    with pytest.raises(QueryError) as caught:
        SearchQuery(model, {"nmae": "x"})

    assert caught.value.field == "nmae"
    assert "name" in caught.value.suggestions


@pytest.mark.parametrize("card, foreign", [
    (PokemonCard, MTGRarity.COMMON),
    (MTGCard,     PokemonRarity.COMMON),
], ids=["pokemon-takes-mtg", "mtg-takes-pokemon"])
def test_a_foreign_enum_member_is_refused(card, foreign):
    """Reject a rarity enum from another game."""
    with pytest.raises(QueryError) as caught:
        SearchQuery(card, {"rarity": foreign})

    assert caught.value.value is foreign


def test_a_fields_own_enum_is_accepted():
    """Accept an enum member from the model's own vocabulary."""
    assert SearchQuery(PokemonCard, {"rarity": PokemonRarity.COMMON}).to_q()
    assert SearchQuery(MTGCard, {"rarity": MTGRarity.COMMON}).to_q()


def test_a_field_one_game_alone_carries_exists_only_there():
    """Allow the Pokédex number field only on Pokémon cards."""
    assert "national_pokedex_numbers" in PokemonCardParams.__annotations__
    assert SearchQuery(
        PokemonCard, {"national_pokedex_numbers": 4},
    ).to_q()

    with pytest.raises(QueryError):
        SearchQuery(MTGCard, {"national_pokedex_numbers": 1})
