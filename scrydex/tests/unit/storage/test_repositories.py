"""Every game's entity store, one parametrised round trip.

`CardRepository` and `ExpansionRepository` hold every query a game's
tables are read and written with, and what a game contributes is only
its two models and its table prefix, both passed to the constructor. So
the round trip belongs in one test over six rows rather than in one file
per game -- which is what the three files this replaces had become:
identical test names, identical assertions, and three of the six games
covered. The two that were not are the two whose surface had already
drifted once.

The records are the recorded payloads under `payloads/<game>/card.json`,
stamped the way `ScrydexResponse.stamp` stamps them, so nothing here
re-embeds a card literal the payload already holds.

Offline throughout: nothing above `ScrydexStorage` is built.
"""
from __future__ import annotations
from datetime import datetime
import asyncio

import pytest

from scrydex.gundam import (
    GundamExpansion,
    GundamCard,
)
from scrydex.lib import TCG
from scrydex.lorcana import (
    LorcanaExpansion,
    LorcanaCard,
)
from scrydex.mtg import (
    MTGExpansion,
    MTGCard,
)
from scrydex.one_piece import (
    OnePieceExpansion,
    OnePieceCard,
)
from scrydex.pokemon import (
    PokemonExpansion,
    PokemonCard,
)
from scrydex.riftbound import (
    RiftboundExpansion,
    RiftboundCard,
)
from scrydex.storage import (
    ExpansionRepository,
    CardRepository,
    ScrydexStorage,
)

from support.payloads import (
    FETCHED_AT,
    payload,
    stamped,
)


# One row per game: the two models its rows validate into, the payload
# recorded for it, and the game it belongs to, which is also what the
# table prefix is composed from. The models are spelled out rather than
# read off `repo.card_model`, because a repository given the wrong one
# would otherwise be asserted against itself and pass.
CASES = [
    (PokemonCard,   PokemonExpansion,   "card",           TCG.POKEMON),
    (MTGCard,       MTGExpansion,       "mtg/card",       TCG.MTG),
    (GundamCard,    GundamExpansion,    "gundam/card",    TCG.GUNDAM),
    (OnePieceCard,  OnePieceExpansion,  "one_piece/card", TCG.ONE_PIECE),
    (LorcanaCard,   LorcanaExpansion,   "lorcana/card",   TCG.LORCANA),
    (RiftboundCard, RiftboundExpansion, "riftbound/card", TCG.RIFTBOUND),
]

every_tcg = pytest.mark.parametrize(
    "case", CASES, ids=[case[3].package for case in CASES],
)


EARLIER = "AAA"
"""
An expansion id that sorts before every game's recorded one.

The reads order by expansion id, and asserting that needs a second
expansion on a known side of the first. Every recorded id begins with a
letter after `A` (`EB05`, `EXBP`, `HYPC`, `KTK`, `RAD`, `me2`), so one
literal serves all six instead of a per-game choice.
"""


@pytest.fixture
def storage(db_path):
    """Yield a temporary store and close it after use."""
    store = ScrydexStorage(db_path)
    yield store
    asyncio.run(store.close())


@pytest.fixture
def prefix(case):
    """The prefix a resource of this game composes for its tables."""
    return f"scrydex_{case[3].package}"


@pytest.fixture
def repo(case, prefix, storage):
    """Return the card repository configured for the current game."""
    return CardRepository(storage.connection, prefix, case[0])


@pytest.fixture
def expansions(case, prefix, storage):
    """The expansion table read back under its own model.

    Not `repo.expansions`, which is the write path a card's carried
    expansion rides along and carries no model to read one back with.
    """
    return ExpansionRepository(storage.connection, prefix, case[1])


@pytest.fixture
def card(case):
    """The recorded card, stamped as a repository receives it."""
    return stamped(payload(case[2]))


def card_at(
    card: dict,
    id:   str,
    *,
    expansion: str | None = None,
    sort:      int = 1,
):
    """The same card again, under a new id, expansion and set position."""
    out = {**card, "id": id, "expansion_sort_order": sort}
    if expansion is not None:
        # `code` moves with `id`: they are the same set code in every
        # game's payload, and leaving them disagreeing would be a
        # record the API never served.
        out["expansion"] = {
            **card["expansion"], "id": expansion, "code": expansion,
        }
    return out


async def upsert(storage, repo, *records) -> None:
    """Store the records together in one transaction."""
    async with storage.transaction():
        for record in records:
            await repo.upsert_card(record)


# The round trip


@every_tcg
async def test_a_card_round_trips_whole(storage, repo, card, case):
    """Check the full card model and fetched timestamp after storage."""
    card_model, *_ = case
    await upsert(storage, repo, card)

    stored = await repo.get_card(card["id"])
    assert stored == card_model.model_validate(card)
    assert stored.fetched_at == datetime.fromisoformat(FETCHED_AT)


@every_tcg
async def test_the_carried_expansion_is_stored_too(
    storage, repo, expansions, card, case,
):
    """Check that a card write saves its expansion and fetched timestamp."""
    _, expansion_model, *_ = case
    await upsert(storage, repo, card)

    # The expansion arrived inside the card and was never requested, so
    # only the write that stored the card can have put it there.
    stored = await expansions.get_expansion(card["expansion"]["id"])
    assert stored == expansion_model.model_validate(card["expansion"])
    assert stored.fetched_at == datetime.fromisoformat(FETCHED_AT)


@every_tcg
async def test_an_absent_card_is_none(repo):
    """Check that a missing card returns `None`."""
    # Absence is answered, not raised: what it means is the resource's
    # decision and not this layer's.
    assert await repo.get_card("no-such-card") is None


# The collection reads


@every_tcg
async def test_the_collection_comes_back_in_expansion_then_set_order(
    storage, repo, card,
):
    """Check that cards are ordered by expansion and set position."""
    # Inserted out of order, and across two expansions, so neither the
    # insert order nor the primary key can be what the read sorts by.
    await upsert(
        storage,
        repo,
        card_at(card, "second-in-set", sort=2),
        card_at(card, "earlier-expansion", expansion=EARLIER, sort=1),
        card_at(card, "first-in-set", sort=1),
    )

    assert [c.id async for c in repo.get_all_cards()] == [
        "earlier-expansion", "first-in-set", "second-in-set",
    ]


@every_tcg
async def test_an_expansions_cards_come_back_filtered_and_in_set_order(
    storage, repo, card,
):
    """Check that an expansion read returns only its cards in set order."""
    held = card["expansion"]["id"]
    await upsert(
        storage,
        repo,
        card_at(card, "second-in-set", sort=2),
        card_at(card, "elsewhere", expansion=EARLIER, sort=1),
        card_at(card, "first-in-set", sort=1),
    )

    assert [c.id for c in await repo.get_expansion_cards(held)] == [
        "first-in-set", "second-in-set",
    ]
    assert await repo.get_expansion_cards("no-such-expansion") == []


@every_tcg
async def test_the_expansion_collection_comes_back_by_id(
    storage, repo, expansions, card,
):
    """Check that all stored expansions are ordered by ID."""
    await upsert(
        storage,
        repo,
        card_at(card, "a", expansion=card["expansion"]["id"]),
        card_at(card, "b", expansion=EARLIER),
    )

    assert [e.id for e in await expansions.get_all_expansions()] == [
        EARLIER, card["expansion"]["id"],
    ]


@every_tcg
async def test_expansions_a_card_carried_do_not_pass_as_a_swept_collection(
    storage, repo, expansions, card, case,
):
    """
    The trap in `ExpansionsResource.get_all`.

    A card sweep fills the expansion table without the expansion
    collection ever being requested, so row count alone would make a
    partial table look complete. Only a coverage row says a sweep
    happened.
    """
    *_, tcg = case
    await upsert(storage, repo, card)
    held = await expansions.get_all_expansions()

    assert len(held) == 1
    assert not await storage.coverage.is_complete(
        f"/{tcg.value}/v1/expansions", len(held),
    )


# The six are the same shape


def test_every_tcg_has_an_entity_suite():
    """Check that the repository cases cover every supported game."""
    # A seventh game is a seventh set of entity tables, and this is
    # what makes it arrive here rather than untested.
    assert {case[3] for case in CASES} == set(TCG)
