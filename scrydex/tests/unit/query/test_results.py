"""`SearchResults`: what a search hands back, and what it pulls.

Offline, no key, no storage, and no query either -- the iterator is fed
a counter, so what is asserted is how many items were pulled from it:
`first` pulls exactly one, a `break` stops the walk where it was, and a
results object is read once.
"""
from __future__ import annotations

from scrydex.query import SearchResults


# SearchResults


async def _counting(limit: int, pulled: list[int]):
    """Yield up to `limit` items and record each pull before yielding."""
    for index in range(limit):
        pulled.append(index)
        yield index


async def test_results_stream_and_collect():
    """Collect the streamed results in iterator order."""
    assert await SearchResults(_counting(3, [])).to_list() == [0, 1, 2]


async def test_first_pulls_exactly_one_item():
    """Pull one item when requesting the first result."""
    pulled: list[int] = []
    assert await SearchResults(_counting(400, pulled)).first() == 0
    assert pulled == [0]


async def test_first_is_none_when_nothing_matched():
    """Return `None` for the first result of an empty walk."""
    assert await SearchResults(_counting(0, [])).first() is None


async def test_results_are_read_once():
    """Drain a results object on its first read."""
    results = SearchResults(_counting(3, []))
    assert await results.to_list() == [0, 1, 2]
    assert await results.to_list() == []
    assert await results.first() is None


async def test_a_break_stops_the_walk():
    """Stop pulling items when the consumer breaks."""
    pulled: list[int] = []
    async for _ in SearchResults(_counting(400, pulled)):
        break
    assert pulled == [0]
