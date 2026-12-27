"""Covers the two page walkers called directly, by one set of rules."""
from __future__ import annotations
import asyncio

import pytest

from endpoint import (
    ConfigurationError,
    PaginationError,
    paginate_async,
    paginate,
)


@pytest.fixture(params=["blocking", "awaited"])
def walk(request):
    """Return a runner giving the pages one walk yields, and its fetches."""
    def run(following, **options):
        fetched = run.fetched = []

        def fetch(token):
            fetched.append(token)
            return token

        async def fetch_later(token):
            return fetch(token)

        async def go():
            return [page async for page in paginate_async(
                0, following.get, fetch_later, **options,
            )]
        if request.param == "blocking":
            return list(paginate(0, following.get, fetch, **options)), fetched
        return asyncio.run(go()), fetched
    return run


def test_a_walk_ends_where_no_page_follows(walk):
    assert walk({}) == ([0], [])
    assert walk({0: 1, 1: 2}) == ([0, 1, 2], [1, 2])


def test_a_walk_that_turns_back_is_stopped(walk):
    with pytest.raises(PaginationError, match="already visited"):
        walk({0: 1, 1: 2, 2: 1})


def test_a_walk_yields_no_more_than_its_limit(walk):
    endless = {at: at + 1 for at in range(2000)}
    with pytest.raises(PaginationError, match=r"after 3 page\(s\)"):
        walk(endless, limit=3)
    assert walk({0: 1, 1: 2}, limit=3)[0] == [0, 1, 2]
    with pytest.raises(PaginationError, match=r"after 1000 page\(s\)"):
        walk(endless)


@pytest.mark.parametrize("limit", [0, -1])
def test_a_limit_no_walk_can_keep_is_refused_before_a_page(walk, limit):
    with pytest.raises(ConfigurationError, match=f"at least 1 page, not {limit}"):
        walk({}, limit=limit)
    assert walk.fetched == []


def test_a_limit_of_one_page_allows_no_other(walk):
    assert walk({}, limit=1) == ([0], [])
    with pytest.raises(PaginationError, match=r"after 1 page\(s\)"):
        walk({0: 1}, limit=1)


def test_an_empty_token_ends_a_walk(walk):
    assert walk({0: ""}) == ([0], [])


def test_a_token_of_zero_is_followed(walk):
    with pytest.raises(PaginationError, match="already visited"):
        walk({0: 0})
    assert walk.fetched == [0]


def test_a_refused_page_is_not_fetched(walk):
    with pytest.raises(PaginationError, match="after 2 page"):
        walk({0: 1, 1: 2}, limit=2)
    assert walk.fetched == [1]


def test_an_awaited_page_is_fetched_only_when_reached():
    fetched = []

    async def fetch(token):
        fetched.append(token)
        return token

    async def go():
        async for _ in paginate_async(0, {0: 1}.get, fetch):
            break

    asyncio.run(go())
    assert fetched == []
