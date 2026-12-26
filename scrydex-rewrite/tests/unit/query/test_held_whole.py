"""Searches over a collection the database holds whole.

A free answer has to be the one the API would have given, so each search
here either finds what it should in the database or is sent to the API.
"""
from __future__ import annotations
from datetime import UTC, date, datetime, timedelta, timezone
from enum import Enum
import asyncio

import pytest

from scrydex.gundam import GundamClient
from scrydex.lorcana import LorcanaClient
from scrydex.mtg import MTGClient
from scrydex.one_piece import OnePieceClient
from scrydex.pokemon import PokemonClient, Rarity, Subtype
from scrydex.query import (
    Source,
    startswith,
    endswith,
    contains,
    between,
    none_of,
    has_all,
    missing,
    any_of,
    before,
    exists,
    after,
    exact,
    gte,
    lte,
    gt,
    lt,
)
from scrydex.riftbound import RiftboundClient

from support.fake_api import FakeAPI
from support.payloads import payload, stamped
from support.stored import write


GAMES = {
    "card":           PokemonClient,
    "lorcana/card":   LorcanaClient,
    "mtg/card":       MTGClient,
    "gundam/card":    GundamClient,
    "one_piece/card": OnePieceClient,
    "riftbound/card": RiftboundClient,
}

DAY  = date(2025, 11, 14)
WEST = timezone(timedelta(hours=-2))


class Name(Enum):
    """A caller's own enum, whose members are not text themselves."""

    FULL = "Mega Charizard X ex"
    PART = "Charizard"


@pytest.fixture
def held():
    """Yield a function that returns a client holding its cards whole."""
    opened = []

    async def build(records, client_type=PokemonClient, times=None):
        api    = FakeAPI()
        client = api.client(client_type)
        opened.append(client)
        cards   = client._cards
        records = [stamped(record) for record in records]
        for record in records if times else ():
            record["fetched_at"] = f"{times[record["id"]]}T00:00:00+00:00"
        path    = cards._expansions.cards.bind(
            expansion_id=records[0]["expansion"]["id"],
        ).page_request(1, 1).path
        api.served[cards._api.page_request(1, 1).path] = records
        storage = client._runtime.storage
        upsert  = cards._repository.upsert
        await write(storage, upsert, *records)
        async with storage.transaction():
            await storage.coverage.upsert(
                path, len(records), datetime.now(UTC),
            )
        return client, api

    yield build

    for client in opened:
        asyncio.run(client.close())


def pokemon(id: str, **fields) -> dict:
    """Return a card of the expansion ``me2``."""
    return {**payload("card"), "id": id, **fields}


async def ids(results) -> list[str]:
    """Return the IDs a search found, in order."""
    return sorted(card.id for card in await results.to_list())


# Routing

@pytest.mark.parametrize("name", GAMES)
@pytest.mark.parametrize("separator", ["/", "-"])
async def test_a_free_answer_holds_every_match(held, name, separator):
    """Find a card by its own values, in any form, in every game."""
    card      = payload(name)
    expansion = {**card["expansion"], "total": 130}
    expansion["release_date"] = "2025-11-14".replace("-", separator)
    card      = {**card, "expansion": expansion, "expansion_sort_order": 7}
    client, api = await held([card], GAMES[name])

    async def free(**params) -> bool:
        api.requests.clear()
        nested  = {"id": exact(expansion["id"]), **params.pop("inside", {})}
        results = client.search_cards(expansion=nested, **params)
        assert await ids(results) == [card["id"]], params
        assert results.complete
        assert (results.source is Source.LOCAL) is (api.requests == [])
        return results.source is Source.LOCAL

    for total in (
        exact("130"), exact(130), gte("9"), gt("129"), lte("130"), lt("1000"),
        between("9", "130"),
    ):
        assert await free(inside={"total": total})
    for day in (
        exact("2025-11-14"), exact("2025/11/14"), exact(DAY),
        exact(datetime(2025, 11, 14)), gte(datetime(2025, 11, 14)),
        lte(datetime(2025, 11, 14)), gte("2025/11/14"), lte("2025-11-14"),
        gte(DAY), between(DAY, "2025-11-14"), after(date(2025, 11, 13)),
        before(date(2025, 11, 15)),
    ):
        assert await free(inside={"release_date": day})
    assert await free(expansion_sort_order=gte("7"))
    assert await free(name=exact(card["name"]))
    assert not await free(inside={"release_date": exact("2025-11")})
    assert not await free(fetched_at=gte(date(2020, 1, 1)))


async def test_a_free_answer_reads_numbers_and_booleans_in_lists(held):
    """Find list members and booleans by the text that spells them."""
    client, api = await held([pokemon("a")])
    scope       = {"id": exact("me2")}

    results = client.search_cards(
        expansion                = {**scope, "is_online_only": exact("false")},
        national_pokedex_numbers = exact("6"),
    )
    assert await ids(results) == ["a"]
    assert results.source is Source.LOCAL
    assert api.requests == []


@pytest.mark.parametrize("term", [
    exact("130"), gte("9"), lt("1000"), between("9", "130"),
])
async def test_a_free_expansion_search_finds_every_match(held, term):
    """Read the values of an expansion search the same way."""
    # Storing the card stores its expansion as well.
    client, api = await held([pokemon("a")])
    storage = client._runtime.storage
    path    = client._expansions._api.page_request(1, 1).path
    async with storage.transaction():
        await storage.coverage.upsert(path, 1, datetime.now(UTC))

    results = client.search_expansions(total=term)

    assert await ids(results) == ["me2"]
    assert results.source is Source.LOCAL
    assert api.requests == []


@pytest.mark.parametrize("term", [gte("9"), gte(9), exact(360)])
async def test_a_number_asked_of_a_text_field_is_bought(held, term):
    """Buy what the API may compare as text."""
    client, api = await held([pokemon("a")])

    results = client.search_cards(expansion={"id": exact("me2")}, hp=term)
    await results.to_list()

    assert results.source is Source.API
    assert len(api.requests) == 1


async def test_a_list_sent_as_bare_text_is_present(held):
    """Count one string as a list of one."""
    client, api = await held([
        pokemon("text", evolves_from="Charmeleon"),
        pokemon("list", evolves_from=["Charmeleon"]),
        pokemon("none", evolves_from=None),
        pokemon("empty", evolves_from=[]),
    ])
    scope = {"id": exact("me2")}

    there = client.search_cards(expansion=scope, evolves_from=exists())
    gone  = client.search_cards(expansion=scope, evolves_from=missing())

    assert await ids(there) == ["list", "text"]
    assert await ids(gone) == ["empty", "none"]
    assert api.requests == []


async def test_as_of_is_the_newest_match_in_any_order(held):
    """Report the newest of the rows read, wherever it comes."""
    times     = {"a": "2026-01-02", "b": "2026-01-03", "c": "2026-01-01"}
    client, _ = await held([
        pokemon(id, expansion_sort_order=n)
        for n, id in enumerate(times)
    ], times=times)

    results = client.search_cards(name="Charizard", local=True)

    assert await ids(results) == ["a", "b", "c"]
    assert results.as_of == datetime(2026, 1, 3, tzinfo=UTC)


# What a local search compares

HP = {
    "low":      "90",
    "high":     "100",
    "signed":   "+1000",
    "padded":   "0050",
    "infinite": "∞",
    "word":     "TG01",
    "partial":  "5a",
    "blank":    "",
    "none":     None,
}


@pytest.mark.parametrize("term, found", [
    (gte("100"), ["high", "signed"]),
    (gte(100), ["high", "signed"]),
    (gt(100), ["signed"]),
    (lt(95.5), ["low", "padded"]),
    (lte("90"), ["low", "padded"]),
    (lt(5), []),
    (lt(90), ["padded"]),
    (between(90, 1000), ["high", "low", "signed"]),
    (gt(0), ["high", "low", "padded", "signed"]),
    (between("50", 100), ["high", "low", "padded"]),
    (exact(0), []),
    (exact(5), []),
    (50, ["padded"]),
    (exact("50"), []),
    (any_of("TG0", 50), ["padded", "word"]),
    (any_of(90, 100), ["high", "low"]),
    (none_of("TG0", 50, 90), [
        "blank", "high", "infinite", "none", "partial", "signed",
    ]),
])
async def test_numbers_compare_as_numbers_and_only_with_numbers(
    held, term, found,
):
    """Read text as a number only where all of it is one."""
    client, _ = await held([pokemon(id, hp=hp) for id, hp in HP.items()])

    assert await ids(client.search_cards(hp=term, local=True)) == found


@pytest.mark.parametrize("term, found", [
    ("2025-11-14", ["dash", "slash"]),
    ("2025/11", ["dash", "slash"]),
    (startswith("2025-11"), ["dash", "slash"]),
    (exact(datetime(2025, 11, 14)), ["dash", "slash"]),
    (gte(datetime(2025, 11, 14, 10)), ["later"]),
    (gt(DAY), ["later"]),
    (lte(datetime(2025, 11, 14, 10)), ["dash", "slash"]),
    (gte(2026), ["later"]),
    (gte(datetime(2025, 11, 14, tzinfo=WEST)), ["later"]),
    (any_of("2026/01", "2024-"), ["later"]),
    (any_of(DAY, "2026/01/01"), ["dash", "later", "slash"]),
    (none_of(DAY), ["later"]),
])
async def test_dates_compare_as_dates_in_either_spelling(held, term, found):
    """Match both separators, and a bound with or without a time."""
    expansion = payload("card")["expansion"]
    client, _ = await held([
        pokemon("slash", expansion={**expansion, "release_date": "2025/11/14"}),
        pokemon("dash", expansion={**expansion, "release_date": "2025-11-14"}),
        pokemon("later", expansion={**expansion, "release_date": "2026/01/01"}),
    ])

    results = client.search_cards(
        expansion={"release_date": term}, local=True,
    )
    assert await ids(results) == found


async def test_a_time_compares_across_zones(held):
    """Compare moments rather than the text of two offsets."""
    client, _ = await held([pokemon("a")])

    # The card is stamped 03:04:05 UTC.
    stamp = datetime(2026, 1, 2, 3, 4, 5)
    for term, found in (
        (gte("2026-01-02T05:00:00+02:00"), ["a"]),
        (gte("2026-01-02T05:05:00+02:00"), []),
        (gt("2026-01-02T03:04:04.999"), ["a"]),
        (lt("2026-01-02T03:04:05.001"), ["a"]),
        (exact("2026-01-02T03:04:05Z"), ["a"]),
        (startswith("2026/01"), ["a"]),
        (startswith(stamp), ["a"]),
        (gte(2026), ["a"]),
        (gt(2026), []),
    ):
        results = client.search_cards(fetched_at=term, local=True)
        assert await ids(results) == found, term


@pytest.mark.parametrize("char, other", [
    ("%", "x"), ("_", "x"), ("\\", "x"), ("/", "-"),
])
@pytest.mark.parametrize("wrap", [
    str, startswith, endswith, contains, any_of,
])
async def test_a_symbol_in_a_value_stands_for_itself(
    held, wrap, char, other,
):
    """Match what `LIKE` or a date gives a meaning only literally."""
    client, _ = await held([
        pokemon("itself", name=f"a{char}b"),
        pokemon("other", name=f"a{other}b"),
        pokemon("without", name="ab"),
    ])

    results = client.search_cards(name=wrap(f"a{char}b"), local=True)
    assert await ids(results) == ["itself"]


@pytest.mark.parametrize("term, found", [
    (Name.FULL, ["a"]),
    (Name.PART, []),
    (exact(Name.FULL), ["a"]),
    (contains(Name.PART), ["a"]),
    (any_of(Name.PART, Name.FULL), ["a"]),
])
async def test_an_enum_that_is_not_text_stands_for_its_value(
    held, term, found,
):
    """Compare with what a member holds."""
    client, _ = await held([pokemon("a")])

    assert await ids(client.search_cards(name=term, local=True)) == found


@pytest.mark.parametrize("term, found", [
    ("ash", ["ash", "ashen", "dash", "dashed"]),
    (contains("ash"), ["ash", "ashen", "dash", "dashed"]),
    (startswith("ash"), ["ash", "ashen"]),
    (endswith("ash"), ["ash", "dash"]),
    (exact("ash"), ["ash"]),
])
async def test_each_text_term_ends_where_it_says(held, term, found):
    """Match at the start, at the end, anywhere or as a whole."""
    names     = ("ash", "ashen", "dash", "dashed")
    client, _ = await held([pokemon(name, name=name) for name in names])

    assert await ids(client.search_cards(name=term, local=True)) == found


async def test_values_keep_their_type_in_a_local_search(held):
    """Match members whole, digits as written, and booleans as such."""
    expansion = payload("card")["expansion"]
    client, _ = await held([
        pokemon("one", rarity="Rare", expansion={
            **expansion, "total": 1, "is_online_only": True,
        }),
        pokemon("many", rarity="Rare Holo", expansion={
            **expansion, "total": 130, "is_online_only": False,
        }),
        pokemon("round", rarity="Common", expansion={
            **expansion, "total": 100, "is_online_only": False,
        }),
    ])

    async def found(**params) -> list[str]:
        return await ids(client.search_cards(**params, local=True))

    assert await found(rarity=Rarity.RARE) == ["one"]
    assert await found(rarity="Rare") == ["many", "one"]
    assert await found(expansion={"total": endswith("00")}) == ["round"]
    assert await found(expansion={"total": exact(True)}) == []
    assert await found(expansion={"is_online_only": True}) == ["one"]
    assert await found(expansion={"is_online_only": exact("false")}) == [
        "many", "round",
    ]


# Long lists

@pytest.mark.parametrize("count", [999, 1100, 5000])
async def test_a_list_of_values_has_no_limit(held, count):
    """Take more values than one SQL expression may hold."""
    names     = [f"card {n}" for n in range(count)]
    client, _ = await held([
        pokemon("in", name=names[-1], subtypes=names),
        pokemon("out", name="other", subtypes=names[1:]),
    ])

    async def found(**params) -> list[str]:
        return await ids(client.search_cards(**params))

    assert await found(name=any_of(*names)) == ["in"]
    assert await found(name=none_of(*names)) == ["out"]
    assert await found(subtypes=has_all(*names)) == ["in"]
    assert await found(
        national_pokedex_numbers=any_of(*range(count)),
    ) == ["in", "out"]


async def test_values_of_every_type_share_one_list(held):
    """Test each value as its own type calls for."""
    client, _ = await held([
        pokemon("both", subtypes=["Basic", "5"]),
        pokemon("one", subtypes=["Basic"]),
        pokemon("null", subtypes=None),
    ])

    async def found(term) -> list[str]:
        return await ids(client.search_cards(subtypes=term))

    assert await found(has_all(Subtype.BASIC, 5)) == ["both"]
    assert await found(has_all("Bas")) == []
    assert await found(any_of(Subtype.BASIC, "x", 7)) == ["both", "one"]
    assert await found(none_of(5)) == ["null", "one"]


async def test_has_all_on_a_single_value(held):
    """Ask that one value equals every one given."""
    client, _ = await held([pokemon("a", name="x"), pokemon("b", name=None)])

    async def found(term) -> list[str]:
        return await ids(client.search_cards(name=term))

    assert await found(has_all("x")) == ["a"]
    assert await found(has_all("x", "y")) == []


async def test_a_date_asked_of_text_matches_only_dates(held):
    """Leave out text SQLite would read as a time, such as a bare number."""
    client, _ = await held([
        pokemon("day", number="2020-01-01", rules=["2020/01/01", "x"]),
        pokemon("number", number="5"),
        pokemon("now", number="now"),
        pokemon("word", number="TG01"),
    ])

    async def found(**params) -> list[str]:
        return await ids(client.search_cards(**params, local=True))

    day = date(2020, 1, 1)
    assert await found(number=lt(DAY)) == ["day"]
    assert await found(number=gt(date(1, 1, 1))) == ["day"]
    assert await found(rules=has_all("x", day)) == ["day"]
    assert await found(rules=has_all(day, "x")) == ["day"]
