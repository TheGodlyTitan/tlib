"""Covers `on_attempt`, `before_send` and credentials renewed ahead of time."""
from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
from functools import partial
import asyncio

import pytest

from endpoint import (
    DeadlineExceededError,
    ConfigurationError,
    EndpointTimeoutError,
    TransportError,
    ExpiringAuth,
    RetryPolicy,
    MemoryCache,
    BearerAuth,
    Resource,
    operation,
    Client,
    mount,
)
from endpoint.testing import list_operations, MockTransport, Route

from library import AWAITED, BLOCKING


OK    = Route.json("GET", "/books/1", {"id": 1})
BUSY  = Route("GET", "/books/1", 503)
RETRY = RetryPolicy(max_attempts=3, base_delay=0.0)


def read(mode, *answers, **settings):
    """Return the events of one call to ``books.get``, whatever it raises."""
    events  = []
    options = {"retry": RETRY, "on_attempt": events.append, **settings}
    library = mode.library(mode.mock(*answers), options, MAX_REDIRECTS=2)
    try:
        mode.run(lambda: library.books.get(1))
    except (TransportError, DeadlineExceededError):
        pass
    return events


# ── What each attempt reports ────────────────────────────────────────────────

def test_a_lost_connection_and_a_status_are_both_reported(mode):
    lost, late = TransportError("lost"), EndpointTimeoutError("late")
    events     = read(mode, lost, late, OK)
    assert [e.error for e in events] == [lost, late, None]
    assert [e.status for e in events] == [None, None, 200]
    assert [e.call.attempt for e in events] == [1, 2, 3]
    assert {e.call.operation for e in events} == {"books.get"}
    assert {e.call.template for e in events} == {"/books/{book_id}"}
    assert len({e.call.call_id for e in events}) == 1
    assert all(e.elapsed >= 0 for e in events)


def test_every_failure_of_a_call_that_never_succeeds_is_reported(mode):
    events = read(mode, *[TransportError("lost")] * 3, OK)
    assert [e.status for e in events] == [None] * 3


def test_a_redirect_belongs_to_the_attempt_that_led_to_it(mode):
    moved  = Route("GET", "/books/1", 302, headers={"Location": "/books/2"})
    second = Route.json("GET", "/books/2", {"id": 2})
    events = read(mode, BUSY, moved, second)
    assert [(e.status, e.call.attempt) for e in events] == [
        (503, 1), (302, 2), (200, 2),
    ]


def test_no_hook_is_shown_a_credential(mode):
    seen   = []
    events = read(
        mode, OK, auth=BearerAuth("s3cr3t"), before_send=seen.append,
    )
    for context in (*seen, *(e.call for e in events)):
        assert "authorization" not in {n.lower() for n in context.request.headers}


def test_a_call_no_operation_declares_has_no_name(mode):
    events  = []
    library = mode.library(mode.mock(OK, OK), {"on_attempt": events.append})
    mode.run(lambda: library.request("GET", "/books/1", dict))
    mode.run(lambda: library.follow("/books/1", dict))
    assert [e.call.operation for e in events] == [None, None]
    assert events[0].call.call_id != events[1].call.call_id


def test_a_revalidation_asked_again_goes_on_counting(mode):
    tagged = Route.json("GET", "/books/1", {"id": 1}, headers={"ETag": '"a"'})
    events = []

    # A signature over the validator, so a 304 cannot be trusted.
    class Signed:
        def apply(self, request):
            signature = request.headers.get("If-None-Match", "none")
            return request.with_headers({"X-Signature": signature})

    library = mode.library(
        mode.mock(tagged, Route("GET", "/books/1", 304), OK),
        {"cache": MemoryCache(), "auth": Signed(), "on_attempt": events.append},
    )
    for _ in range(2):
        mode.run(lambda: library.books.get(1))
    assert [(e.status, e.call.attempt) for e in events] == [
        (200, 1), (304, 1), (200, 2),
    ]


class Leaves(Resource[dict]):
    PATH = "/leaves"

    @operation.get("/", next_page=lambda page, sent: page.get("next"))
    def list(self) -> dict: ...


class Branches(Resource[dict]):
    PATH = "/branches/{branch}"

    @mount()
    def leaves(self) -> Leaves: ...


class Tree(Client):
    HOST = "https://tree.test"

    @mount()
    def branches(self) -> Branches: ...


def test_a_name_and_a_template_are_those_list_operations_gives():
    events = []
    api    = Tree(on_attempt=events.append, transport=MockTransport([
        Route.json("GET", "/branches/a/leaves", {"next": "/more"}),
        Route.json("GET", "/more", {}),
    ]))
    pages = [*api.branches.bind(branch="a").leaves.list.pages()]
    assert len(pages) == 2

    info, = list_operations(api)
    assert {(e.call.operation, e.call.template) for e in events} == {
        (info.name, info.path),
    }
    # Each page is a call of its own.
    assert len({e.call.call_id for e in events}) == 2
    assert [e.call.attempt for e in events] == [1, 1]


# ── Waiting before a request ─────────────────────────────────────────────────

@pytest.fixture(params=["plain", "awaited"])
def hook(request, mode):
    """Return what makes a function the kind of hook this mode takes."""
    if request.param == "plain":
        return lambda function: function
    if mode is BLOCKING:
        pytest.skip("a blocking client cannot await")

    def wrap(function):
        async def awaited(context):
            await asyncio.sleep(0)
            function(context)
        return awaited
    return wrap


def test_it_runs_before_every_request_and_before_on_request(mode, hook):
    order   = []
    library = mode.library(mode.mock(BUSY, OK), {
        "retry":       RETRY,
        "before_send": hook(lambda context: order.append(context.attempt)),
        "on_request":  lambda request: order.append("request"),
    })
    mode.run(lambda: library.books.get(1))
    assert order == [1, "request", 2, "request"]


def test_raising_refuses_the_call(mode, hook):
    class Refused(Exception):
        pass

    def refuse(context):
        raise Refused(context.operation)

    transport = mode.mock(OK)
    library   = mode.library(
        transport, {"before_send": hook(refuse), "retry": RETRY},
    )
    with pytest.raises(Refused, match="books.get"):
        mode.run(lambda: library.books.get(1))
    assert transport.calls == []


def test_an_awaited_wait_is_ended_at_the_deadline():
    async def wait(context):
        await asyncio.sleep(30)

    transport = AWAITED.mock(OK)
    library   = AWAITED.library(
        transport, {"before_send": wait, "deadline": 0.05},
    )
    with pytest.raises(DeadlineExceededError):
        AWAITED.run(lambda: library.books.get(1))
    assert transport.calls == []


def test_a_wait_past_the_deadline_sends_nothing(mode, clock):
    def wait(context):
        assert context.request.expires == clock.now + 1
        clock.now += 2

    transport = mode.mock(OK)
    library   = mode.library(transport, {"before_send": wait, "deadline": 1.0})
    with pytest.raises(DeadlineExceededError):
        mode.run(lambda: library.books.get(1))
    assert transport.calls == []


async def later(context):
    pass


@pytest.mark.parametrize("given", [later, partial(later), "not a function"])
def test_a_hook_a_blocking_client_cannot_call_is_refused(given):
    with pytest.raises(ConfigurationError, match="before_send"):
        BLOCKING.library(BLOCKING.mock(), {"before_send": given})


@pytest.mark.parametrize("limits", [{}, {"deadline": 5.0}])
@pytest.mark.filterwarnings("ignore:coroutine")
def test_a_coroutine_from_a_plain_function_is_not_ignored(limits):
    library = BLOCKING.library(
        BLOCKING.mock(OK), {"before_send": lambda c: later(c), **limits},
    )
    with pytest.raises(ConfigurationError, match="cannot await"):
        library.books.get(1)


def test_on_attempt_is_never_awaited(mode):
    with pytest.raises(ConfigurationError, match="on_attempt"):
        mode.library(mode.mock(), {"on_attempt": later})


# ── Renewing before a refusal ────────────────────────────────────────────────

class Expiring:
    """Credentials that expire when told to."""

    def __init__(self, renews=True):
        self.number  = 0
        self.expired = True
        self.renews  = renews
        self.answers = []

    def apply(self, request):
        return request.with_headers({"Authorization": f"Bearer {self.number}"})

    def needs_refresh(self):
        return self.expired

    def refresh(self, response):
        self.answers.append(response)
        if self.renews:
            self.number += 1
            self.expired = False
        return self.renews


class AsyncExpiring(Expiring):
    async def refresh(self, response):
        await asyncio.sleep(0)
        return super().refresh(response)


def sent(transport):
    return [call.headers.get("Authorization") for call in transport.calls]


@pytest.mark.parametrize("kind", [Expiring, AsyncExpiring])
def test_the_first_request_is_sent_with_what_was_renewed(mode, kind):
    if mode is BLOCKING and kind is AsyncExpiring:
        pytest.skip("a blocking client cannot await")
    auth      = kind()
    transport = mode.mock(OK, OK)
    library   = mode.library(transport, {"auth": auth})
    for _ in range(2):
        mode.run(lambda: library.books.get(1))
    assert isinstance(auth, ExpiringAuth)
    assert sent(transport) == ["Bearer 1", "Bearer 1"]
    assert auth.answers == [None]


def test_what_could_not_be_renewed_is_sent_as_it_is(mode):
    auth      = Expiring(renews=False)
    transport = mode.mock(OK)
    library   = mode.library(transport, {"auth": auth})
    mode.run(lambda: library.books.get(1))
    assert sent(transport) == ["Bearer 0"]


def test_a_401_after_an_early_renewal_still_renews(mode):
    auth      = Expiring()
    transport = mode.mock(Route("GET", "/books/1", 401), OK)
    library   = mode.library(transport, {"auth": auth})
    mode.run(lambda: library.books.get(1))
    assert sent(transport) == ["Bearer 1", "Bearer 2"]
    assert [each and each.status_code for each in auth.answers] == [None, 401]


def test_an_unsigned_request_renews_nothing(mode):
    auth    = Expiring()
    library = mode.library(mode.mock(routes=[
        Route.json("GET", "/x", {}, host="https://other.test"),
    ]), {"auth": auth})
    mode.run(lambda: library.request("GET", "https://other.test/x", dict))
    assert auth.answers == []


def test_calls_made_together_renew_once(mode):
    auth      = Expiring() if mode is BLOCKING else AsyncExpiring()
    transport = mode.mock(routes=[OK])
    library   = mode.library(transport, {"auth": auth})
    if mode is BLOCKING:
        with ThreadPoolExecutor(8) as pool:
            [*pool.map(lambda _: library.books.get(1), range(40))]
    else:
        async def go():
            await asyncio.gather(*(library.books.get(1) for _ in range(40)))
        asyncio.run(go())
    assert sent(transport) == ["Bearer 1"] * 40
    assert auth.answers == [None]


def test_an_awaited_needs_refresh_is_refused(mode):
    class Wrong(Expiring):
        async def needs_refresh(self):
            return True

    with pytest.raises(ConfigurationError, match="needs_refresh"):
        mode.library(mode.mock(), {"auth": Wrong()})
