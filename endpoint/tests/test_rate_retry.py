"""Covers retries that read an error's class and a reported reset."""
from __future__ import annotations
from email.utils import formatdate
import asyncio
import time

import pytest

from endpoint import (
    AsyncClient,
    AsyncResource,
    Client,
    ForbiddenError,
    HTTPStatusError,
    Resource,
    mount,
    operation,
    RateLimitError,
    RateLimitReset,
    Response,
    RetryPolicy,
    Stream,
)
from endpoint.testing import AsyncMockTransport, MockTransport, Route


FAST = RetryPolicy(base_delay=0.0)


def classify(response):
    return RateLimitError if "x-spent" in response.headers else None


class Things(Resource[dict]):
    PATH = "/things"

    @operation("GET", "/")
    def read(self) -> dict: ...

    @operation("GET", "/", errors={403: ForbiddenError})
    def strict(self) -> dict: ...

    @operation("GET", "/")
    def download(self) -> Stream: ...

    @operation("POST", "/")
    def create(self) -> dict: ...


class Own(Things):
    ERRORS = {418: RateLimitError}


class Api(Client):
    HOST   = "https://api.test"
    ERRORS = {403: classify}

    @mount()
    def things(self) -> Things: ...

    @mount()
    def own(self) -> Own: ...


class AsyncThings(AsyncResource[dict]):
    PATH = "/things"

    @operation("GET", "/")
    async def read(self) -> dict: ...


class AsyncApi(AsyncClient):
    HOST   = "https://api.test"
    ERRORS = {403: classify}

    @mount()
    def things(self) -> AsyncThings: ...


def answer(status, method="GET", **headers):
    named = {name.replace("_", "-"): text for name, text in headers.items()}
    return Route.json(method, "/things", {}, status, headers=named)


def count(call, *answers, retry=FAST):
    """Return how many requests one call sent, whether or not it failed."""
    transport = MockTransport()
    transport.script(*answers)
    try:
        call(Api(transport=transport, retry=retry))
    except HTTPStatusError:
        pass
    return len(transport.calls)


# ── Judged By Class ──────────────────────────────────────────────────────────

SPENT = answer(403, x_spent="1")


@pytest.mark.parametrize("call", [
    lambda api: api.things.read(),
    lambda api: api.things.download().close(),
    lambda api: api.things.request("GET", "/", dict),
    lambda api: api.request("GET", "/things", dict),
    lambda api: api.follow("https://api.test/things", dict),
])
def test_a_status_classified_as_a_rate_limit_is_retried(call):
    assert count(call, SPENT, answer(200)) == 2


def test_an_awaited_call_is_judged_by_class_too():
    transport = AsyncMockTransport()
    transport.script(SPENT, answer(200))
    asyncio.run(AsyncApi(transport=transport, retry=FAST).things.read())
    assert len(transport.calls) == 2


def test_the_same_status_with_another_class_is_not_retried():
    assert count(lambda api: api.things.read(), answer(403)) == 1


def test_the_nearest_rule_decides():
    assert count(lambda api: api.things.strict(), SPENT) == 1
    teapot = answer(418)
    assert count(lambda api: api.own.read(), teapot, answer(200)) == 2
    assert count(lambda api: api.things.read(), teapot) == 1
    assert count(
        lambda api: api.own.request("GET", "/", dict), teapot, answer(200),
    ) == 2


def test_a_request_unsafe_to_repeat_is_still_sent_once():
    assert count(
        lambda api: api.things.create(), answer(403, "POST", x_spent="1"),
    ) == 1


def test_a_policy_that_leaves_429_out_leaves_every_rate_limit_out():
    policy = RetryPolicy(base_delay=0.0, statuses=frozenset({503}))
    assert count(lambda api: api.things.read(), SPENT, retry=policy) == 1


def test_an_apis_own_verdict_on_a_429_still_stands():
    class Refusing(RetryPolicy):
        def should_retry(self, response: Response) -> bool:
            return False

    assert count(
        lambda api: api.things.read(), answer(429), retry=Refusing(),
    ) == 1


# ── Waiting For The Reset ────────────────────────────────────────────────────

RESET = RetryPolicy(max_delay=60, reset_after=RateLimitReset())


def spent(reset, **headers):
    return Response(403, headers={
        "x-ratelimit-remaining": "0", "x-ratelimit-reset": reset, **headers,
    }, content=b"")


def moment(seconds):
    return str(int(time.time()) + seconds)


def test_a_spent_allowance_waits_for_its_reset():
    assert 28 <= RESET.next_delay(1, spent(moment(30))) <= 30
    assert RESET.next_delay(1, spent(moment(-5)))  == 0
    assert RESET.next_delay(1, spent(moment(600))) is None
    assert RESET.next_delay(3, spent(moment(30)))  is None


@pytest.mark.parametrize("in_seconds, reset, wait", [
    (True, "0.9", 0.9), (False, "1000000030.5", 30.5),
])
def test_a_fraction_of_a_second_is_waited_out(in_seconds, reset, wait):
    reply = spent(reset, date=formatdate(1_000_000_000, usegmt=True))
    assert RateLimitReset(in_seconds=in_seconds)(reply) == wait


@pytest.mark.parametrize("left, reset, in_seconds, wait", [
    ("1",  "12",        True,  None),
    ("-1", "12",        True,  12),
    ("0",  "-5",        True,  0),
    ("0",  "999999990", False, 0),
])
def test_only_a_spent_allowance_waits_and_never_below_zero(
    left, reset, in_seconds, wait,
):
    reply = Response(429, content=b"", headers={
        "x-ratelimit-remaining": left, "x-ratelimit-reset": reset,
        "date": formatdate(1_000_000_000, usegmt=True),
    })
    assert RateLimitReset(in_seconds=in_seconds)(reply) == wait


@pytest.mark.parametrize("in_seconds", [True, False])
@pytest.mark.parametrize("reset", ["nan", "inf", "-inf"])
def test_a_reset_that_is_no_time_says_nothing(reset, in_seconds):
    assert RateLimitReset(in_seconds=in_seconds)(spent(reset)) is None


def test_a_wrong_local_clock_does_not_matter():
    sent  = 1_000_000_000
    reply = spent(str(sent + 20), date=formatdate(sent, usegmt=True))
    assert RESET.next_delay(1, reply) == 20


def test_retry_after_wins_over_the_reset():
    reply = spent(moment(30), **{"retry-after": "7"})
    assert RESET.next_delay(1, reply) == 7


@pytest.mark.parametrize("headers", [
    {"x-ratelimit-remaining": "4", "x-ratelimit-reset": "9999999999"},
    {"x-ratelimit-reset": "9999999999"},
    {"x-ratelimit-remaining": "0"},
    {"x-ratelimit-remaining": "0", "x-ratelimit-reset": "soon"},
])
def test_without_a_spent_allowance_and_a_reset_it_backs_off(headers):
    delay = RESET.next_delay(1, Response(429, headers=headers, content=b""))
    assert 0 <= delay <= RESET.base_delay


def test_a_lost_connection_backs_off():
    assert 0 <= RESET.next_delay(1, None) <= RESET.base_delay


def test_the_headers_and_the_form_can_be_named():
    policy = RetryPolicy(reset_after=RateLimitReset(
        remaining="RateLimit-Remaining", reset="RateLimit-Reset",
        in_seconds=True,
    ))
    reply = Response(429, content=b"", headers={
        "ratelimit-remaining": "0", "ratelimit-reset": "12",
    })
    assert policy.next_delay(1, reply) == 12


def test_any_function_may_name_the_wait():
    policy = RetryPolicy(reset_after=lambda response: 3.0)
    assert policy.next_delay(1, Response(429, headers={}, content=b"")) == 3


def test_a_policy_told_nothing_guesses_as_before():
    delay = RetryPolicy().next_delay(1, spent(moment(3000)))
    assert 0 <= delay <= 0.5
