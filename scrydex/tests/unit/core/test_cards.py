"""What each game's namespace declares, now that one resource serves all six.

Offline, and no client: the shared `CardsResource` reads `model` and
`path` on every request it makes, so a game declaring the wrong
`card_model` would page the right endpoint into the wrong table. That
declaration is the only one left, and the path is the resource's own.

And one card, retrieved: the wiring each game's resource owns, what
a second get is served from, what a record answers without its stored
body, and the public surface a namespace is left with. That contract is
written once and inherited by six games, so it is asserted once here
over every one of them -- what a game does differently is a row in
`CASES`. The payloads under ``payloads/`` are real recorded responses
with their ``{"data": ...}`` envelope stripped. Nothing here reaches
the network or needs a key. The page walks are in test_collection.py.
"""
from __future__ import annotations

import asyncio
import inspect

import pytest

from scrydex.core.cards import CardsResource
from scrydex.riftbound.namespace import RiftboundNamespace
from scrydex.one_piece.namespace import OnePieceNamespace
from scrydex.lorcana.namespace import LorcanaNamespace
from scrydex.pokemon.namespace import PokemonNamespace
from scrydex.gundam.namespace import GundamNamespace
from scrydex.mtg.namespace import MTGNamespace
from scrydex.riftbound.models import RiftboundCard
from scrydex.one_piece.models import OnePieceCard
from scrydex.lorcana.models import LorcanaCard
from scrydex.pokemon.models import PokemonCard
from scrydex.gundam.models import GundamCard
from scrydex.mtg.models import MTGCard
from scrydex.errors import ModelValidationError
from scrydex.storage import ScrydexStorage

from support.cases import CASES, Case, Wired, with_includes, without_includes


# The namespace and the card model it declares. One `CardsResource`
# serves all six: the by-expansion endpoint is documented for three of
# them and implemented for all -- see api-endpoints.md.
CARD_MODELS = [
    (PokemonNamespace,   PokemonCard),
    (LorcanaNamespace,   LorcanaCard),
    (MTGNamespace,       MTGCard),
    (GundamNamespace,    GundamCard),
    (OnePieceNamespace,  OnePieceCard),
    (RiftboundNamespace, RiftboundCard),
]


@pytest.mark.parametrize("namespace_cls, model", CARD_MODELS)
def test_a_namespace_declares_the_card_model_its_resource_pages_into(
    namespace_cls, model,
):
    assert namespace_cls.CARD_MODEL is model
    assert CardsResource.PATH == "cards"


def _ids(case: Case) -> str:
    return case.namespace.GAME.name.lower()


@pytest.fixture
def wired(request, db_path):
    storage = ScrydexStorage(db_path)
    yield Wired(request.param, storage)
    asyncio.run(storage.close())


def _over(cases: list[Case]):
    return pytest.mark.parametrize(
        "wired", cases, ids=[_ids(c) for c in cases], indirect=True,
    )


every_tcg = _over(CASES)


# Wiring


@every_tcg
def test_each_resource_owns_its_own_path(wired):
    assert wired.cards_resource.PATH == "cards"
    assert wired.cards_resource._url(wired.card_id) == wired.card_path
    assert wired.expansions_resource.PATH == "expansions"
    assert (
        wired.expansions_resource._url(wired.expansion_id)
        == wired.expansion_path
    )


@every_tcg
async def test_a_card_validates_into_its_own_games_model(wired):
    card  = (await wired.cards_resource.get(wired.card_id))
    model = wired.case.card_model
    assert isinstance(card, model)
    assert card.id == wired.card_id


# One card


@every_tcg
async def test_a_card_is_served_from_storage_on_the_second_get(wired):
    assert (await wired.cards_resource.get(wired.card_id)).id == wired.card_id
    await wired.cards_resource.get(wired.card_id)
    assert wired.paths == [wired.card_path]


@every_tcg
async def test_a_card_is_served_from_its_record_not_the_stored_response(wired):
    # Two things can answer a second `get` without a request: the entity
    # record, and the stored response the record was built from. Dropping
    # the body leaves only the record, so this is the one assertion that
    # tells the two apart.
    await wired.cards_resource.get(wired.card_id)
    async with wired.storage.transaction():
        await wired.storage.responses.delete_path(wired.card_path)

    assert (await
        wired.cards_resource.get(wired.card_id)
    ).id == wired.card_id
    assert wired.paths == [wired.card_path]


@every_tcg
async def test_every_card_request_asks_for_every_include(wired):
    # One request, one key, whatever the caller asked to be told about:
    # the `include` fields cost nothing, so they are never left off.
    await wired.cards_resource.get(wired.card_id)
    assert await wired.storage.responses.get(wired.card_key) is not None
    assert await wired.storage.responses.get(wired.card_path) is None


@every_tcg
async def test_a_stored_card_answers_a_caller_wanting_pop_reports(wired):
    # The reports came with the plain card, because every request asks for
    # them, so the caller who needs them is served from storage and pays
    # nothing -- which is the point of asking for them always.
    wired.http.bodies[wired.card_path] = with_includes(wired.card)

    await wired.cards_resource.get(wired.card_id)
    card = (await
        wired.cards_resource.get(
            wired.card_id, pop_reports=True, raw_prices=True,
        )
    )
    assert card.id == wired.card_id
    assert wired.paths == [wired.card_path]


@every_tcg
async def test_a_card_stored_without_prices_is_bought_again(wired):
    # A row written before the SDK asked for prices does not satisfy a
    # caller who needs them, so it is passed over rather than returned
    # short. Such a row's body was keyed without `include` too, so there
    # is nothing to replay and the second request is a real one.
    wired.http.bodies[wired.card_path] = without_includes(wired.card)
    await wired.cards_resource.get(wired.card_id)
    async with wired.storage.transaction():
        await wired.storage.responses.delete_path(wired.card_path)

    wired.http.bodies[wired.card_path] = with_includes(wired.card)
    card = (await wired.cards_resource.get(wired.card_id, raw_prices=True))
    assert card.variants[0].prices
    assert wired.paths == [wired.card_path] * 2


@every_tcg
async def test_fetch_ignores_a_stored_body_by_default(wired):
    await wired.cards_resource.get(wired.card_id)
    await wired.cards_resource.fetch(wired.card_id)
    # `fetch` is the call that means "send one", so it did.
    assert wired.paths == [wired.card_path] * 2


@every_tcg
async def test_fetch_with_stored_ok_replays_the_body_it_already_paid_for(wired):
    await wired.cards_resource.get(wired.card_id)
    await wired.cards_resource.fetch(wired.card_id, stored_ok=True)
    assert wired.paths == [wired.card_path]


@every_tcg
async def test_fetch_writes_both_the_record_and_the_body(wired):
    await wired.cards_resource.fetch(wired.card_id)
    # What came back is always stored, both halves of it: the record a
    # later `get` reads, and the body that record was parsed from.
    assert await wired.repository.get_card(wired.card_id) is not None
    assert await wired.storage.responses.get(wired.card_key) is not None


@every_tcg
async def test_a_payload_the_models_reject_is_still_stored_and_not_paid_for_twice(
    wired,
):
    # `name` is required of every game's card model, so a body without
    # one is a response the SDK cannot parse and the caller still owns.
    wired.http.bodies[wired.card_path] = {
        key: value for key, value in wired.card.items() if key != "name"
    }

    with pytest.raises(ModelValidationError):
        await wired.cards_resource.fetch(wired.card_id)
    assert await wired.storage.responses.get(wired.card_key) is not None

    with pytest.raises(ModelValidationError):
        await (
            wired.cards_resource.fetch(wired.card_id, stored_ok=True)
        )
    assert wired.paths == [wired.card_path]


# The public surface


@every_tcg
def test_no_public_fetch_survives_on_the_namespace(wired):
    # Every retrieval the caller makes is a `get_`. `fetch` is the
    # private wrapper around a request, reached through a resource and
    # never from out here -- so a `fetch_` on a namespace is a leak.
    assert [
        name for name in dir(wired.namespace) if name.startswith("fetch")
    ] == []


@every_tcg
def test_every_game_has_the_same_card_limit_default(wired):
    # The default used to be 100 on Pokemon and `None` on the other
    # five, with each game's docstring explaining its own as the
    # deliberate one. One shared method is one default -- unbounded, with
    # the catalogue's size on each game's class docstring so the credit
    # cost is readable before the call. See
    # docs/proposals/v4/complete/001-collapse-per-domain-copies.md,
    # open question 1.
    get_all_cards = wired.namespace.get_all_cards
    limit         = inspect.signature(
        get_all_cards,
    ).parameters["limit"]
    assert limit.default is None
    assert limit.kind is inspect.Parameter.POSITIONAL_OR_KEYWORD


@every_tcg
def test_every_game_takes_the_same_name_for_a_card_id(wired):
    # Pokemon's copy called it `id` and the other five `card_id`, so a
    # caller passing it by keyword could not move between games.
    get_card = wired.namespace.get_card
    assert "card_id" in inspect.signature(
        get_card,
    ).parameters
