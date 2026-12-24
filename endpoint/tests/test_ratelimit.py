"""Covers reading and tracking an API's allowance."""
from __future__ import annotations

import pytest

from endpoint import RateLimit, RateLimitTracker, Response, integer_header
from endpoint.testing import Route


def reply(remaining, limit="60"):
    return Response(200, {
        "X-RateLimit-Limit": limit, "X-RateLimit-Remaining": remaining,
    })


@pytest.mark.parametrize("text, number", [
    ("7", 7), ("600.0", 600), ("-1", -1), ("", None), ("soon", None),
    ("inf", None), ("nan", None),
])
def test_a_header_is_read_as_a_whole_number(text, number):
    assert integer_header(Response(200, {"X-Left": text}), "x-left") == number


def test_an_absent_header_is_none():
    assert integer_header(Response(200), "x-left") is None


def test_a_known_reading_answers_for_itself():
    reading = RateLimit.read(reply("10"))
    assert reading == RateLimit(limit=60, remaining=10, reset=None)
    assert (reading.is_known, reading.used) == (True, 50)
    assert (reading.is_below(10), reading.is_below(11)) == (False, True)
    assert (reading.is_exhausted, RateLimit(1, 0).is_exhausted) == (False, True)
    assert str(reading) == "10/60 requests remaining"


def test_an_unknown_reading_claims_nothing():
    unknown = RateLimit(limit=60)
    assert (unknown.is_known, unknown.used) == (False, None)
    assert (unknown.is_exhausted, unknown.is_below(10 ** 6)) == (False, False)
    assert RateLimit(remaining=1).used is None
    assert str(unknown) == "rate limit unknown"


def test_a_tracker_keeps_the_last_known_reading(mode):
    tracker = RateLimitTracker()
    left    = {"x-ratelimit-limit": "60", "x-ratelimit-remaining": "9"}
    library = mode.library(mode.mock(
        Route.json("GET", "/books/1", {"id": 1}, headers=left),
        Route.json("GET", "/books/1", {"id": 1}),
    ), {"on_response": tracker})
    for _ in range(2):
        mode.run(lambda: library.books.get(1))
    assert (tracker.responses, tracker.current.remaining) == (2, 9)
    assert str(tracker) == "2 response(s), 9/60 requests remaining"


def test_a_reading_with_no_limit_names_none():
    assert str(RateLimit(remaining=9)) == "9 requests remaining"
    assert str(RateLimit(limit=0, remaining=0)) == "0/0 requests remaining"


def test_a_later_reading_replaces_an_earlier_one():
    tracker = RateLimitTracker()
    for left in ("9", "8"):
        tracker(reply(left))
    assert tracker.current.remaining == 8


def test_an_api_may_name_its_own_headers():
    names    = {"limit": "RateLimit-Limit", "remaining": "RateLimit-Remaining",
                "reset": "RateLimit-Reset"}
    response = Response(200, {
        "ratelimit-limit": "9", "ratelimit-remaining": "3", "ratelimit-reset": "5",
    })
    assert RateLimit.read(response, **names) == RateLimit(9, 3, 5)
    assert not RateLimit.read(response).is_known
    tracker = RateLimitTracker(**names)
    tracker(response)
    assert tracker.current == RateLimit(9, 3, 5)
