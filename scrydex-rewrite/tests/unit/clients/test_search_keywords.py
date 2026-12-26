"""Each game's typed search keywords are ones its searches accept."""
from __future__ import annotations
from typing import TYPE_CHECKING

import pytest

from scrydex import QueryError
from scrydex.query import exists

from support.games import GAMES, PRODUCT_GAMES

if TYPE_CHECKING:
    from support.games import Game


SEARCHES = [
    (game, "search_cards", game.card_params, game.card_model)
    for game in GAMES
] + [
    (game, "search_expansions", game.expansion_params, game.expansion_model)
    for game in GAMES
] + [
    (game, "search_products", game.product_params, game.product_model)
    for game in PRODUCT_GAMES
]


@pytest.mark.parametrize(
    "game, search, params, model",
    SEARCHES,
    ids=[f"{game.attribute}-{search}" for game, search, *_ in SEARCHES],
)
def test_every_keyword_is_accepted_and_names_a_field(
    game: Game, search: str, params: type, model: type, open_client,
):
    ask = getattr(open_client(game.client), search)
    assert params.__annotations__
    for key in params.__annotations__:
        assert key in model.model_fields, key
        # A query is checked when it is made, before anything is read.
        ask(**{key: exists()})
    with pytest.raises(QueryError):
        ask(no_such_field="x")
