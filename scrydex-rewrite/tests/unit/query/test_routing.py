"""`local=None`: which source answers, and what has to be proved first.

Offline. A seeded expansion with a coverage row that vouches for it, and
a `FakeHTTP` that records every path asked for -- so "no request was
sent" is an assertion here rather than a hope.

These are credit tests, both ways round. A query routed to the database
that the API would have answered differently is the whole design's
failure mode, so the two things that have to hold before a free answer
is served each get a test that *fails them*: a loose text term, and a
coverage row whose count differs from the rows held. A query routed to
the API that the database could have answered for free is a credit
spent for nothing, which the first test catches.

The exhaustiveness test at the end is the cheap guard on the stability
table being a third enumeration of the operator set: a new `Op` nobody
classified would silently fall out of auto mode.
"""
from __future__ import annotations
from datetime import (
    datetime,
    UTC,
)
import asyncio
import sys

import pytest

from scrydex.errors import QueryError
from scrydex.pokemon import (
    PokemonClient,
    PokemonCard,
    Rarity,
)
from scrydex.query import (
    SearchQuery,
    contains,
    Source,
    any_of,
    exact,
)
from scrydex.query.op import BOOLEAN, Op
from scrydex.query.search_term import is_mode_stable, SearchTerm
from scrydex.storage import CardRepository

from support.fake_api import FakeAPI
from support.payloads import (
    payload,
    stamped,
)
from support.stored import write


CARD = payload("card")

CARDS_PATH = "/pokemon/v1/cards"
BASE1_PATH = "/pokemon/v1/expansions/base1/cards"

# The member, not the string: a bare `str` renders loose on both
# sides and is therefore *not* mode-stable, which is the whole
# point of the classification.
RARITY = Rarity(CARD["rarity"])

# Three cards of one expansion, which the coverage row below then calls
# the whole of it.
HELD = [
    stamped(
        {
            **CARD,
            "id": f"base1-{n}",
            "name": name,
            "expansion": {**CARD["expansion"], "id": "base1"},
        },
    )
    for n, name in enumerate(("Charizard", "Blastoise", "Venusaur"), 1)
]


@pytest.fixture
def namespace():
    """Yield a factory for seeded clients of a `FakeAPI`."""
    opened: list[PokemonClient] = []

    async def build(*, coverage: int | None = len(HELD), cards=HELD):
        """Seed cards and optional coverage before returning a client.

        Parameters
        ----------
        coverage : `int` | `None`
            Covered card count, in cards. `None` omits the coverage row.
        """
        # Every path answers as a collection, so a routing mistake shows up
        # as a recorded request rather than an error.
        api    = FakeAPI({CARDS_PATH: HELD, BASE1_PATH: HELD})
        client = api.client(PokemonClient)
        opened.append(client)
        storage = client._runtime.storage
        repo    = CardRepository(
            storage.connection, "scrydex_pokemon", PokemonCard,
        )
        await write(storage, repo.upsert, *cards)
        if coverage is not None:
            async with storage.transaction():
                await storage.coverage.upsert(
                    BASE1_PATH, coverage, datetime.now(UTC),
                )
        return client, api, storage

    yield build

    for client in opened:
        asyncio.run(client.close())


def _stable_query():
    """Build mode-stable filters scoped to one expansion."""
    return {"expansion.id": exact("base1"), "rarity": RARITY}


# When the database may answer

async def test_a_stable_query_over_a_vouched_scope_is_answered_free(namespace):
    """Use local storage for a stable query backed by coverage."""
    built, api, _ = await namespace()

    results = built.search_cards(**_stable_query(), local=None)
    # Undecided until the walk starts: the choice is two reads of the
    # database, and `search_cards` is a `def`.
    assert results.source is None

    found = await results.to_list()

    assert sorted(card.id for card in found) == [c["id"] for c in HELD]
    assert api.paths == []
    assert results.source is Source.LOCAL
    assert results.complete is True
    assert results.as_of is not None


async def test_the_default_is_auto_and_answers_the_same_query_free(namespace):
    """Choose local storage by default when coverage permits it."""
    # The flip: a caller expressing no preference gets the cheap
    # correct source, where there is one.
    built, api, _ = await namespace()

    results = built.search_cards(**_stable_query())
    await results.to_list()

    assert api.paths == []
    assert results.source is Source.LOCAL


async def test_local_false_still_buys_what_auto_would_serve_free(namespace):
    """Honor an explicit API source even when local coverage qualifies."""
    # The way back to the old default, for a caller who wants the API's
    # answer and the API's ordering.
    built, api, _ = await namespace()

    results = built.search_cards(**_stable_query(), local=False)
    await results.to_list()

    assert api.paths == [CARDS_PATH]
    assert results.source is Source.API


async def test_any_of_is_answered_locally_where_local_false_refuses(namespace):
    """Route a local-only operator locally and reject it in API mode."""
    built, api, _ = await namespace()

    query = {
        "expansion.id": exact("base1"),
        "name": any_of("Charizard", "Blastoise"),
    }

    # The same filter the API has no form for at all, which is why it is
    # classified stable: a query carrying one has one possible source.
    # `local=False` is refused where the search was called, rather than
    # several frames into the walk.
    with pytest.raises(QueryError, match="no source"):
        built.search_cards(**query, local=False)

    found = await built.search_cards(**query, local=None).to_list()

    assert sorted(card.id for card in found) == ["base1-1", "base1-2"]
    assert api.paths == []


async def test_a_local_only_query_answers_from_the_database_unvouched(
    namespace,
):
    """Serve local-only filters from unverified rows with incomplete
    results.
    """
    # No coverage row vouches for base1 here. The one source there is
    # answers, and `complete` says the rows were not vouched for.
    built, api, _ = await namespace(coverage=None)

    results = built.search_cards(
        name=any_of("Charizard", "Blastoise"),
        **{"expansion.id": exact("base1")},
    )
    found = await results.to_list()

    assert sorted(card.id for card in found) == ["base1-1", "base1-2"]
    assert results.source is Source.LOCAL
    assert results.complete is False
    assert api.paths == []


# When it may not

async def test_a_loose_text_term_is_bought_rather_than_guessed(namespace):
    """Route loose text filters to the API."""
    built, api, _ = await namespace()

    results = built.search_cards(
        name=contains("Char"),
        **{"expansion.id": exact("base1")},
        local=None,
    )
    await results.to_list()

    # SQLite LIKE folds case only for ASCII.
    assert api.paths == [CARDS_PATH]
    assert results.source is Source.API


async def test_an_unvouched_scope_is_bought(namespace):
    """Fall back to the API when the scope has no coverage row."""
    built, api, _ = await namespace(coverage=None)

    results = built.search_cards(**_stable_query(), local=None)
    await results.to_list()

    assert api.paths == [CARDS_PATH]
    assert results.source is Source.API


async def test_a_scope_pruned_below_its_count_is_bought(namespace):
    """Fall back to the API when pruning invalidates the coverage count."""
    # The row still claims three; the table holds two. `is_complete`
    # compares the count, which is why routing asks it and not
    # `is_fresh` -- whose own docstring records this hole.
    built, api, _ = await namespace(coverage=len(HELD), cards=HELD[:2])

    results = built.search_cards(**_stable_query(), local=None)
    await results.to_list()

    assert api.paths == [CARDS_PATH]
    assert results.source is Source.API


async def test_an_unscoped_query_is_bought(namespace):
    """Send a query without expansion scope to the API."""
    built, api, _ = await namespace()

    results = built.search_cards(rarity=RARITY, local=None)
    await results.to_list()

    # Nothing bounds it to a set of expansions, so nothing can vouch
    # for it -- however much of it the database happens to hold.
    assert api.paths == [CARDS_PATH]
    assert results.source is Source.API


async def test_a_limited_local_answer_does_not_claim_to_be_complete(namespace):
    """Mark a truncated local walk incomplete."""
    built, api, _ = await namespace()

    results = built.search_cards(**_stable_query(), local=None, limit=1)
    found   = await results.to_list()

    assert len(found) == 1
    assert results.source is Source.LOCAL
    assert results.complete is False
    assert api.paths == []


async def test_a_break_leaves_a_local_answer_incomplete(namespace):
    """Keep local results incomplete when iteration stops early."""
    built, api, _ = await namespace()

    results = built.search_cards(**_stable_query(), local=None)
    async for _ in results:
        break

    # The rows are vouched for; the read was not finished. `complete`
    # answers for what was read, the same way it does on the API path.
    assert results.source is Source.LOCAL
    assert results.complete is False
    assert api.paths == []


async def test_a_limit_that_cut_nothing_leaves_a_bought_answer_complete(
    namespace,
):
    """Keep what the walk found when routing chose the API."""
    built, _, _ = await namespace()

    results = built.search_cards(rarity=RARITY, limit=len(HELD))
    await results.to_list()

    assert results.source is Source.API
    assert results.complete is True


# The two accessors routing reads

@pytest.mark.parametrize(
    "query, expected",
    [
        (
            SearchQuery(PokemonCard, {"expansion.id": exact("base1")}),
            frozenset({"base1"}),
        ),
        (
            SearchQuery(PokemonCard, {"expansion.id": any_of("a", "b")}),
            frozenset({"a", "b"}),
        ),
        (
            SearchQuery(PokemonCard, {
                "expansion":    {"id": any_of("a", "b")},
                "expansion.id": any_of("b", "c"),
            }),
            frozenset({"b"}),
        ),
        (
            SearchQuery(PokemonCard, {
                "expansion.id": exact("a"),
                "name":         exact("Charizard"),
            }),
            frozenset({"a"}),
        ),
        (SearchQuery(PokemonCard, {"id": exact("base1")}), None),
        (SearchQuery(PokemonCard, {"expansion.id": "base1"}), None),
        (SearchQuery(PokemonCard, {"name": "Charizard"}), None),
    ],
)
def test_scope_answers_for_the_clauses_that_bound_a_query(query, expected):
    """Resolve expansion scope from exact or any-of filters."""
    assert query.scope() == expected


@pytest.mark.parametrize("op", sorted(set(Op) - BOOLEAN))
def test_every_comparison_is_classified_one_way_or_the_other(op):
    """Require a mode-stability classification for every comparison
    operator.
    """
    # Not an assertion about the answer -- an assertion that there *is*
    # one. An `Op` nobody classified would fall out of auto mode and
    # nothing else here would notice.
    assert isinstance(is_mode_stable(SearchTerm(op, ("x",))), bool)


def test_the_boolean_operator_is_not_a_comparison():
    """Keep conjunction outside the comparison operator set."""
    # One of them: a query is an AND of clauses and nothing builds an
    # `OR` or a `NOT` node any more.
    assert BOOLEAN == {Op.AND}


async def test_two_different_scopes_are_bought(namespace):
    """Leave it to the API whether two spellings of an ID are one."""
    built, api, _ = await namespace()

    results = built.search_cards(
        expansion={"id": exact("base1")}, **{"expansion.id": exact("BASE1")},
    )
    await results.to_list()

    assert api.paths == [CARDS_PATH]
    assert results.source is Source.API


@pytest.mark.parametrize("local", [True, None])
async def test_a_free_search_left_early_is_ended_at_once(namespace, local):
    """Leave no walk for the garbage collector to end later."""
    built, _, _ = await namespace()
    left:  list[object] = []
    hooks = sys.get_asyncgen_hooks()
    sys.set_asyncgen_hooks(finalizer=left.append)
    try:
        await built.search_cards(**_stable_query(), local=local).first()
    finally:
        sys.set_asyncgen_hooks(*hooks)

    assert left == []


@pytest.mark.parametrize("expansion_id", ["", ".."])
async def test_an_id_no_path_can_carry_is_bought(namespace, expansion_id):
    """Route to the API rather than raise while choosing a source."""
    built, api, _ = await namespace()

    results = built.search_cards(**{"expansion.id": exact(expansion_id)})
    await results.to_list()

    assert api.paths == [CARDS_PATH]
    assert results.source is Source.API


@pytest.mark.parametrize("local", [False, True, None])
@pytest.mark.parametrize("limit", [1, 3])
async def test_complete_says_whether_every_match_was_handed_out(
    namespace, local, limit,
):
    """Report `complete` for an API walk only if the limit cut nothing."""
    built, _, _ = await namespace()

    results = built.search_cards(**_stable_query(), local=local, limit=limit)
    await results.to_list()

    # A local answer under a limit claims nothing, and an explicit
    # `local=True` never does.
    assert results.complete is (local is False and limit == 3)
