"""`SearchResults`: what a search hands back, and what it pulls.

Offline, no key, no storage, and no query either -- the iterator is fed
a counter, so what is asserted is how many items were pulled from it:
`first` pulls exactly one, a `break` stops the walk where it was, and a
results object is read once.
"""
from __future__ import annotations

from scrydex.query import SearchResults, Source


# SearchResults


async def _counting(
    limit: int, pulled: list[int], closed: list[bool] | None = None,
):
    """Yield up to `limit` items, and record each pull and the end."""
    try:
        for index in range(limit):
            pulled.append(index)
            yield index
    finally:
        if closed is not None:
            closed.append(True)


async def test_results_stream_and_collect():
    """Collect the streamed results in iterator order."""
    results = SearchResults(_counting(3, []))

    assert results.source is Source.API
    assert await results.to_list() == [0, 1, 2]


async def test_first_pulls_exactly_one_item():
    """Pull one item when requesting the first result."""
    pulled: list[int] = []
    assert await SearchResults(_counting(400, pulled)).first() == 0
    assert pulled == [0]


async def test_first_ends_the_walk_before_it_returns():
    """Leave nothing of the walk to run later."""
    closed: list[bool] = []
    walk = _counting(400, [], closed)

    await SearchResults(walk).first()

    assert closed == [True]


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


async def test_a_read_after_a_break_does_not_resume_the_walk():
    """Pull nothing more once a read has begun, even an unfinished one."""
    pulled: list[int] = []
    results = SearchResults(_counting(400, pulled))
    async for _ in results:
        break

    assert await results.to_list() == []
    assert pulled == [0]
