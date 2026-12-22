"""Checks the Congress.gov client against the live, read-only API.

Each listing must return items that decoded to something: every model
field is optional, so a renamed key would otherwise read as empty.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
import asyncio

import pytest

from endpoint import (
    AuthenticationError,
    BadRequestError,
    NotFoundError,
)
from congress.client import (
    MAX_PAGE_SIZE,
    AsyncCongress,
)
from congress.errors import CongressError
from congress.models import (
    AmendmentType,
    BillType,
    LawType,
)
from congress.ratelimit import RateLimitTracker
from congress.sorting import (
    Direction,
    SortField,
    Sort,
)

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable
    from typing import Any


BILL      = {"congress": 117, "bill_type": BillType.HR, "bill_number": 3076}
AMENDMENT = {
    "congress":         117,
    "amendment_type":   AmendmentType.SAMDT,
    "amendment_number": 2137,
}
MEMBER    = {"bioguide_id": "S001176"}

AT_ONCE = 4
"""Requests in flight together. Some listings take several seconds."""

LISTINGS: dict[str, tuple[str, Callable[[Any], Awaitable[Any]]]] = {
    "bills":       ("number", lambda c: c.bills.list(limit=2)),
    "by congress": ("number", lambda c: c.bills.by_congress(117, limit=2)),
    "house bills": ("number", lambda c: c.house_bills.bind(
        congress=117).list(limit=2)),
    "actions":     ("text", lambda c: bill(c).actions.list(limit=2)),
    "cosponsors":  ("bioguide_id", lambda c: bill(c).cosponsors.list(limit=2)),
    "summaries":   ("text", lambda c: bill(c).summaries.list(limit=2)),
    "titles":      ("title", lambda c: bill(c).titles.list(limit=2)),
    "text":        ("formats", lambda c: bill(c).text.list(limit=2)),
    "subjects":    ("name", lambda c: bill(c).subjects.list(limit=2)),
    "related":     ("number", lambda c: bill(c).related.list(limit=2)),
    "committees":  ("system_code", lambda c: bill(c).committees.list(limit=2)),
    "amended":     ("number", lambda c: bill(c).amendments.list(limit=2)),
    "laws":        ("number", lambda c: c.laws.by_congress(118, limit=2)),
    "laws typed":  ("number", lambda c: c.laws.by_type(
        118, LawType.PUBLIC, limit=2)),
    "amendments":  ("number", lambda c: c.amendments.list(limit=2)),
    "amendments of a congress": ("number", lambda c: c.amendments.by_congress(
        117, limit=2)),
    "amendments of a type":     ("number", lambda c: c.amendments.by_type(
        117, AmendmentType.SAMDT, limit=2)),
    "amendment actions":        ("text", lambda c: c.amendments.item.bind(
        **AMENDMENT).actions.list(limit=2)),
    "amendment cosponsors":     ("bioguide_id", lambda c: c.amendments.item.bind(
        **AMENDMENT).cosponsors.list(limit=2)),
    "members":     ("bioguide_id", lambda c: c.members.list(
        limit=2, current_member=True)),
    "members of a congress":    ("bioguide_id", lambda c: c.members.by_congress(
        118, limit=2)),
    "members of a state":       ("bioguide_id", lambda c: c.members.by_state(
        "LA", limit=2)),
    "members of a district":    ("bioguide_id", lambda c: c.members.by_district(
        "LA", 4, limit=2)),
    "sponsored":   ("number", lambda c: c.members.item.bind(
        **MEMBER).sponsored.list(limit=2)),
    "cosponsored": ("number", lambda c: c.members.item.bind(
        **MEMBER).cosponsored.list(limit=2)),
    "congresses":  ("name", lambda c: c.congresses.list(limit=2)),
}


def bill(client: AsyncCongress) -> Any:
    """Return the one bill whose collections are all known to be filled."""
    return client.bills.item.bind(**BILL)


async def together(*calls: Awaitable[Any]) -> list[Any]:
    """Return every call's result, `AT_ONCE` in flight at a time."""
    gate = asyncio.Semaphore(AT_ONCE)

    async def one(call: Awaitable[Any]) -> Any:
        async with gate:
            return await call

    return await asyncio.gather(*map(one, calls))


def test_every_listing_returns_items_its_model_reads(congress_key):
    async def go():
        async with AsyncCongress(congress_key) as client:
            return await together(*(call(client) for _, call in LISTINGS.values()))

    empty = [
        name for (name, (field, _)), page in zip(LISTINGS.items(), run(go()))
        if not page.items or not getattr(page.items[0], field)
    ]
    assert not empty


def test_each_record_is_the_one_asked_for(congress_key):
    async def go():
        async with AsyncCongress(congress_key) as client:
            return await together(
                client.bills.item.retrieve(**BILL),
                client.house_bills.bind(congress=117).retrieve(3076),
                client.laws.retrieve(118, LawType.PUBLIC, 1),
                client.amendments.item.retrieve(**AMENDMENT),
                client.members.item.retrieve(**MEMBER),
                client.congresses.retrieve(116),
                client.congresses.current(),
            )

    found, house, law, amendment, member, past, current = run(go())
    assert found.citation == house.citation == "HR 3076"
    assert law.citation      == "HJRES 26"
    assert amendment.number  == "2137"
    assert member.served_terms
    assert past.number       == 116
    assert current.sessions


@pytest.mark.parametrize("field, read", [
    (SortField.UPDATE_DATE, "update_date"),
    (SortField.INTRODUCED_DATE, "introduced_date"),
])
def test_both_sort_fields_hold_across_pages(congress_key, field, read):
    async def walk(client, direction):
        dates = []
        async for item in client.bills.by_type.items(
            117, BillType.HR, limit=5, sort=Sort(field, direction),
        ):
            dates.append(getattr(item, read))
            if len(dates) >= 10:
                break
        return dates

    async def go():
        async with AsyncCongress(congress_key) as client:
            return await together(*(walk(client, way) for way in Direction))

    rising, falling = run(go())
    assert rising  == sorted(rising)
    assert falling == sorted(falling, reverse=True)
    assert rising[0] < falling[0]


def test_a_walk_reaches_the_end_without_repeating(congress_key):
    async def go():
        async with AsyncCongress(congress_key) as client:
            pages = bill(client).cosponsors.list.pages(limit=60)
            return [page async for page in pages]

    pages = run(go())
    found = [item.bioguide_id for page in pages for item in page.items]
    assert len(pages) == 2
    assert len(found) == len(set(found)) == pages[0].pagination.count


def test_a_page_holds_at_most_the_documented_maximum(congress_key):
    async def go():
        async with AsyncCongress(congress_key) as client:
            return await client.bills.by_congress(117, limit=MAX_PAGE_SIZE + 50)

    assert len(run(go()).items) == MAX_PAGE_SIZE


def test_a_failure_carries_the_explanation(congress_key):
    async def go():
        async with (
            AsyncCongress(congress_key) as client,
            AsyncCongress("not-a-key") as refused,
        ):
            return await asyncio.gather(
                client.bills.item.retrieve(117, BillType.HR, 999_999),
                client.bills.list(from_date_time="nonsense"),
                refused.congresses.current(),
                return_exceptions = True,
            )

    missing, rejected, unknown = run(go())
    assert isinstance(missing, NotFoundError)
    assert isinstance(rejected, BadRequestError)
    assert isinstance(unknown, AuthenticationError)
    assert all(isinstance(e, CongressError) for e in (missing, rejected, unknown))
    assert missing.detail  == "No Bill matches the given query."
    assert "does not match format" in str(rejected)
    assert unknown.code    == "API_KEY_INVALID"


def test_the_allowance_is_reported(congress_key):
    tracker = RateLimitTracker()

    async def go():
        async with AsyncCongress(congress_key, on_response=tracker) as client:
            await client.congresses.current()

    run(go())
    assert tracker.current.is_known
    assert tracker.current.limit


def run(coro: Any) -> Any:
    return asyncio.run(coro)
