"""Covers retries, deadlines, redirects and revalidation, in both modes.

`clock` replaces time, so the waits are asserted and never made.
"""
from __future__ import annotations
from fractions import Fraction
from typing import Annotated
from decimal import Decimal
from threading import Event, Lock, Thread

import pytest

from endpoint import (
    RequestValidationError,
    DeadlineExceededError,
    EndpointTimeoutError,
    InternalServerError,
    ConfigurationError,
    HTTPStatusError,
    RateLimitError,
    RequestOptions,
    TransportError,
    MemoryCache,
    RetryBudget,
    RetryPolicy,
    ApiKeyAuth,
    AsyncResource,
    BearerAuth,
    Resource,
    mount,
    operation,
    Response,
    Header,
)
from endpoint.retry import policy as policy_module
from endpoint.testing import Route

from library import BLOCKING, HOST, Book


OK     = Route.json("GET", "/books/1", {"id": 1})
BUSY   = Route.json("GET", "/books/1", {}, 503)
POLICY = RetryPolicy(max_attempts=4, base_delay=1.0, max_delay=3.0)


@pytest.fixture(autouse=True)
def longest(monkeypatch):
    """Make every random wait its upper bound."""
    monkeypatch.setattr(policy_module, "uniform", lambda low, high: high)


def mounted_as(component):
    """Return a mount of `component`, for a client made inside a test."""
    def mounted(self): ...

    mounted.__annotations__ = {"return": component}
    return mount()(mounted)


def moved(location, status=302, path="/books/1", method="GET"):
    return Route(method, path, status, b"", {"Location": location})


# ── Retries ──────────────────────────────────────────────────────────────────

def test_waits_double_to_their_ceiling_and_attempts_run_out(mode, clock):
    transport = mode.mock(routes=[BUSY])
    library   = mode.library(transport, {"retry": POLICY})
    with pytest.raises(InternalServerError):
        mode.run(lambda: library.books.get(1))
    assert clock.waits == [1.0, 2.0, 3.0]
    assert len(transport.calls) == 4


def test_the_last_lost_connection_is_what_the_caller_sees(mode, clock):
    lost      = [TransportError("first"), TransportError("last")]
    transport = mode.mock(*lost, OK)
    policy    = RetryPolicy(max_attempts=2, base_delay=1.0)
    library   = mode.library(transport, {"retry": policy})
    with pytest.raises(TransportError, match="last"):
        mode.run(lambda: library.books.get(1))
    assert clock.waits == [1.0]


def test_the_defaults_make_three_attempts(mode, clock):
    library = mode.library(mode.mock(routes=[BUSY]), {"retry": RetryPolicy()})
    with pytest.raises(InternalServerError):
        mode.run(lambda: library.books.get(1))
    assert clock.waits == [0.5, 1.0]


@pytest.mark.parametrize("status, repeated", [
    (400, False), (404, False), (408, True), (409, False), (425, False),
    (429, True), (500, True), (501, False), (502, True), (503, True),
    (504, True),
])
def test_only_a_passing_failure_is_repeated(mode, clock, status, repeated):
    transport = mode.mock(Route("GET", "/books/1", status), OK)
    library   = mode.library(transport, {"retry": POLICY})
    if repeated:
        assert mode.run(lambda: library.books.get(1)) == Book(1)
    else:
        with pytest.raises(HTTPStatusError):
            mode.run(lambda: library.books.get(1))
    assert len(transport.calls) == 1 + repeated


@pytest.mark.parametrize("method, repeated", [
    ("GET", True), ("HEAD", True), ("PUT", True), ("DELETE", True),
    ("OPTIONS", True), ("POST", False), ("PATCH", False),
])
def test_a_mutation_is_not_repeated(mode, clock, method, repeated):
    transport = mode.mock(
        Route(method, "/books/1", 503), Route(method, "/books/1", 200),
    )
    library = mode.library(transport, {"retry": POLICY})
    if repeated:
        mode.run(lambda: library.request(method, "/books/1", Response))
    else:
        with pytest.raises(InternalServerError):
            mode.run(lambda: library.request(method, "/books/1", Response))
    assert len(transport.calls) == 1 + repeated


@pytest.mark.parametrize("asked, waits", [("3", [3.0]), ("0", [0.0]), ("3.5", [])])
def test_a_requested_wait_is_made_exactly_or_not_at_all(mode, clock, asked, waits):
    limited = Route("GET", "/books/1", 429, b"", {"Retry-After": asked})
    library = mode.library(mode.mock(limited, OK), {"retry": POLICY})
    if waits:
        assert mode.run(lambda: library.books.get(1)) == Book(1)
    else:
        with pytest.raises(RateLimitError):
            mode.run(lambda: library.books.get(1))
    assert clock.waits == waits


@pytest.mark.parametrize("asked, repeated", [("30", True), ("31", False)])
def test_the_defaults_wait_thirty_seconds_at_most(mode, clock, asked, repeated):
    limited   = Route("GET", "/books/1", 429, b"", {"Retry-After": asked})
    transport = mode.mock(limited, OK)
    library   = mode.library(transport, {"retry": RetryPolicy()})
    if repeated:
        assert mode.run(lambda: library.books.get(1)) == Book(1)
    else:
        with pytest.raises(RateLimitError):
            mode.run(lambda: library.books.get(1))
    assert len(transport.calls) == 1 + repeated


@pytest.mark.parametrize("status", [420, 509])
def test_a_status_declared_a_rate_limit_is_repeated(mode, clock, status):
    transport = mode.mock(Route("GET", "/books/1", status), OK)
    library   = mode.library(
        transport, {"retry": POLICY}, ERRORS={status: RateLimitError},
    )
    assert mode.run(lambda: library.books.get(1)) == Book(1)
    assert len(transport.calls) == 2


@pytest.mark.parametrize("wrong", [-1.0, float("nan"), float("inf"), float("-inf")])
@pytest.mark.parametrize("setting", ["base_delay", "max_delay"])
def test_a_policy_refuses_a_wait_nobody_can_make(setting, wrong):
    with pytest.raises(ConfigurationError, match=setting):
        RetryPolicy(**{setting: wrong})


def test_a_policy_may_wait_for_no_time_at_all(mode, clock):
    policy  = RetryPolicy(base_delay=0, max_delay=0)
    library = mode.library(mode.mock(BUSY, OK), {"retry": policy})
    assert mode.run(lambda: library.books.get(1)) == Book(1)
    assert clock.waits == [0]


@pytest.mark.parametrize("reset, waits", [(-5.0, [0.0]), (float("nan"), [])])
def test_a_reset_already_past_means_no_wait(mode, clock, reset, waits):
    policy  = RetryPolicy(reset_after=lambda response: reset)
    library = mode.library(mode.mock(BUSY, OK), {"retry": policy})
    if waits:
        assert mode.run(lambda: library.books.get(1)) == Book(1)
    else:
        with pytest.raises(InternalServerError):
            mode.run(lambda: library.books.get(1))
    assert clock.waits == waits


def test_a_policy_needs_an_attempt():
    assert RetryPolicy(max_attempts=1).next_delay(1, None) is None
    with pytest.raises(ConfigurationError, match="at least one attempt"):
        RetryPolicy(max_attempts=0)


def test_a_budget_is_spent_whole_and_earned_in_parts():
    budget = RetryBudget(capacity=2, refill=0.5)
    assert [budget.spend() for _ in range(3)] == [True, True, False]
    budget.earn()
    assert not budget.spend()
    budget.earn()
    assert budget.spend()
    for _ in range(9):
        budget.earn()
    assert budget.tokens == 2
    default = RetryBudget()
    assert (default.capacity, default.tokens, default.refill) == (10, 10, 0.1)


def test_ten_successes_earn_one_whole_retry():
    budget = RetryBudget()
    while budget.spend():
        pass
    for _ in range(10):
        budget.earn()
    assert budget.spend()
    assert not budget.spend()
    assert budget.tokens >= 0


@pytest.mark.parametrize("number, parts", [(float, 10), (Decimal, 3), (Fraction, 3)])
def test_a_retry_earned_through_rounding_keeps_the_number_type(number, parts):
    budget = RetryBudget(number(2), number(1) / number(parts))
    while budget.spend():
        pass
    for _ in range(parts):
        budget.earn()
    assert budget.spend()
    assert (type(budget.tokens), budget.tokens) == (number, 0)
    budget.earn()
    assert type(budget.tokens) is number


def test_a_budget_may_be_empty_or_earn_nothing():
    assert not RetryBudget(capacity=0).spend()
    assert RetryBudget(refill=0).refill == 0


def test_a_budget_shared_by_threads_gives_each_token_once(monkeypatch):
    moved = Event()  # The second thread is at the lock, or past it.

    class Watched:
        def __init__(self):
            self.lock = Lock()

        def __enter__(self):
            if not self.lock.acquire(blocking=False):
                moved.set()
                self.lock.acquire()

        def __exit__(self, *error):
            self.lock.release()

    class Raced(RetryBudget):
        """Lets a second thread spend while the first is reading."""

        rival: Thread | None = None

        @property
        def tokens(self):
            held = self.held
            if self.rival is None:
                self.rival = Thread(target=second)
                self.rival.start()
                assert moved.wait(5)
            return held

        @tokens.setter
        def tokens(self, value):
            self.held = value

    def second():
        given.append(budget.spend())
        moved.set()

    monkeypatch.setattr("endpoint.retry.budget.Lock", Watched)
    given: list[bool] = []
    budget = Raced(capacity=1)
    given.append(budget.spend())
    assert budget.rival is not None
    budget.rival.join()
    assert sorted(given) == [False, True]


def test_a_success_earns_and_a_failure_does_not(mode, clock):
    budget    = RetryBudget(capacity=2, refill=0.5)
    policy    = RetryPolicy(max_attempts=2, base_delay=0.0, budget=budget)
    transport = mode.mock(BUSY, OK, BUSY, BUSY)
    library   = mode.library(transport, {"retry": policy})
    mode.run(lambda: library.books.get(1))
    assert budget.tokens == 1.5
    with pytest.raises(InternalServerError):
        mode.run(lambda: library.books.get(1))
    assert budget.tokens == 0.5


KEPT = Route("GET", "/books/1", 200, b'{"id": 1}', {"etag": '"a"'})
SAME = Route("GET", "/books/1", 304, b"", {"etag": '"a"'})


def test_an_answer_of_not_modified_refills_the_budget(mode, clock):
    budget  = RetryBudget(capacity=10, refill=1)
    options = {"retry": RetryPolicy(budget=budget), "cache": MemoryCache()}
    library = mode.library(mode.mock(KEPT, *[SAME] * 4), options)
    budget.tokens = 0
    for _ in range(5):
        assert mode.run(lambda: library.books.get(1)) == Book(1)
    assert budget.tokens == 5


def test_a_policy_that_names_not_modified_still_repeats_it(mode, clock):
    policy    = RetryPolicy(base_delay=0.0, statuses={304})
    transport = mode.mock(KEPT, SAME, KEPT)
    library   = mode.library(transport, {"retry": policy, "cache": MemoryCache()})
    for _ in range(2):
        assert mode.run(lambda: library.books.get(1)) == Book(1)
    assert len(transport.calls) == 3


# ── Deadlines ────────────────────────────────────────────────────────────────

def test_a_wait_inside_the_deadline_is_made(mode, clock):
    transport = mode.mock(BUSY, OK)
    library   = mode.library(transport, {"retry": POLICY, "deadline": 1.5})
    assert mode.run(lambda: library.books.get(1)) == Book(1)
    assert clock.waits == [1.0]
    assert [call.timeout for call in transport.calls] == [1.5, 0.5]


def test_a_wait_reaching_the_deadline_is_not_made(mode, clock):
    library = mode.library(
        mode.mock(BUSY, OK), {"retry": POLICY, "deadline": 1.0},
    )
    with pytest.raises(InternalServerError):
        mode.run(lambda: library.books.get(1))
    assert clock.waits == []


@pytest.mark.parametrize("timeout, sent", [(0.4, 0.4), (9.0, 1.5), (None, 1.5)])
def test_the_shorter_of_timeout_and_deadline_is_sent(mode, clock, timeout, sent):
    transport = mode.mock(OK)
    options   = RequestOptions(timeout=timeout, deadline=1.5)
    library   = mode.library(transport)
    mode.run(lambda: library.request("GET", "/books/1", Book, options=options))
    assert transport.last.timeout == sent


def test_a_timeout_under_a_deadline_is_a_deadline_error(mode, clock):
    slow    = EndpointTimeoutError("slow")
    library = mode.library(mode.mock(slow, OK), {"deadline": 1.0})
    with pytest.raises(DeadlineExceededError, match=r"1.0s, after 1 attempt") as caught:
        mode.run(lambda: library.books.get(1))
    assert caught.value.__cause__ is slow


def test_a_timeout_shorter_than_the_deadline_is_a_timeout_error(mode, clock):
    library = mode.library(
        mode.mock(EndpointTimeoutError("slow"), OK),
        {"timeout": 0.1, "deadline": 60.0},
    )
    with pytest.raises(EndpointTimeoutError, match="slow") as caught:
        mode.run(lambda: library.books.get(1))
    assert not isinstance(caught.value, DeadlineExceededError)


def test_a_lost_connection_under_a_deadline_stays_what_it_is(mode, clock):
    library = mode.library(
        mode.mock(TransportError("lost"), OK), {"deadline": 1.0},
    )
    with pytest.raises(TransportError, match="lost"):
        mode.run(lambda: library.books.get(1))


@pytest.mark.parametrize("taken", [1.0, 1.5])
def test_a_connection_lost_at_the_deadline_is_a_deadline_error(mode, clock, taken):
    def slow(_):
        clock.now += taken

    library = mode.library(
        mode.mock(TransportError("lost"), OK),
        {"deadline": 1.0, "on_request": slow},
    )
    with pytest.raises(DeadlineExceededError, match="did not finish"):
        mode.run(lambda: library.books.get(1))


def test_a_redirect_answered_past_the_deadline_is_not_followed(mode, clock):
    def slow(_):
        clock.now += 3.0

    transport = mode.mock(moved("/books/2"))
    library   = mode.library(
        transport, {"deadline": 2.0, "on_response": slow}, MAX_REDIRECTS=1,
    )
    with pytest.raises(DeadlineExceededError, match="ran out of time"):
        mode.run(lambda: library.books.get(1))
    assert len(transport.calls) == 1


def test_a_deadline_covers_every_redirect(mode, clock):
    def slow(_):
        clock.now += 1.0

    transport = mode.mock(moved("/books/2"), moved("/books/3", path="/books/2"))
    library   = mode.library(
        transport, {"deadline": 2.0, "on_response": slow}, MAX_REDIRECTS=5,
    )
    with pytest.raises(DeadlineExceededError, match="ran out of time"):
        mode.run(lambda: library.books.get(1))
    assert [call.timeout for call in transport.calls] == [2.0, 1.0]


# ── Redirects ────────────────────────────────────────────────────────────────

SECRETS = {
    "Authorization":       "s3cr3t",
    "Proxy-Authorization": "s3cr3t",
    "Cookie":              "s3cr3t",
    "x-api-key":           "s3cr3t",
}


@pytest.mark.parametrize("target, signed", [
    ("/books/2", True),
    ("https://library.test:443/books/2", True),
    ("http://library.test/books/2", False),
    ("https://library.test:8443/books/2", False),
    ("https://other.library.test/books/2", False),
    ("//cdn.test/books/2", False),
    ("https://library.test@cdn.test/books/2", False),
])
def test_only_the_same_origin_sees_a_credential(mode, target, signed):
    transport = mode.mock(moved(target), Route.json("GET", "/books/2", {"id": 2}))
    library   = mode.library(transport, {
        "auth": ApiKeyAuth("s3cr3t", "X-Own"), "headers": {**SECRETS, "X-Kept": "1"},
    }, MAX_REDIRECTS=1)
    assert mode.run(lambda: library.books.get(1)) == Book(2)
    kept = {**SECRETS, "X-Own": "s3cr3t"} if signed else {}
    assert transport.last.headers == {**kept, "X-Kept": "1"}


def test_a_chain_that_left_the_origin_stays_unsigned(mode):
    transport = mode.mock(
        moved("https://cdn.test/books/2"),
        moved(f"{HOST}/books/3", path="/books/2"),
        Route.json("GET", "/books/3", {"id": 3}),
    )
    library = mode.library(
        transport, {"auth": BearerAuth("s3cr3t")}, MAX_REDIRECTS=2,
    )
    assert mode.run(lambda: library.books.get(1)) == Book(3)
    assert transport.calls[1].headers == transport.calls[2].headers == {}


@pytest.mark.parametrize("status", [301, 302, 303, 307, 308])
def test_a_read_follows_every_redirect_and_a_write_only_a_303(mode, status):
    landed    = Route.json("GET", "/books/9", {"id": 9})
    transport = mode.mock(moved("/books/9", status), landed)
    library   = mode.library(transport, MAX_REDIRECTS=1)
    assert mode.run(lambda: library.books.get(1)) == Book(9)

    kept      = {"Accept": "a/b", "X-Kept": "1"}
    transport = mode.mock(moved("/books/9", status, "/books", "POST"), landed)
    library   = mode.library(transport, {"headers": kept}, MAX_REDIRECTS=1)
    if status == 303:
        assert mode.run(lambda: library.books.add(Book(1))) == Book(9)
        assert transport.last.content is None
        assert transport.last.headers == kept
    else:
        with pytest.raises(HTTPStatusError):
            mode.run(lambda: library.books.add(Book(1)))
        assert len(transport.calls) == 1


@pytest.mark.parametrize("answer", [
    Route("GET", "/books/1", 302),
    Route("GET", "/books/1", 300, b"", {"Location": "/books/2"}),
    moved("ftp://library.test/books/2"),
    moved("javascript:alert(1)"),
])
def test_what_names_no_http_address_is_not_followed(mode, answer):
    transport = mode.mock(answer)
    library   = mode.library(transport, MAX_REDIRECTS=5)
    with pytest.raises(HTTPStatusError):
        mode.run(lambda: library.books.get(1))
    assert len(transport.calls) == 1


def test_a_redirect_carries_its_own_query_only(mode):
    transport = mode.mock(moved("/books/1?b=2"), OK)
    library   = mode.library(transport, {"params": {"a": "1"}}, MAX_REDIRECTS=1)
    mode.run(lambda: library.books.get(1))
    assert [call.query for call in transport.calls] == [
        (("a", "1"),), (("b", "2"),),
    ]


def test_a_redirected_stream_is_closed_and_the_last_is_not(mode):
    transport = mode.mock(
        moved("/books/2/text", path="/books/1/text"),
        Route("GET", "/books/2/text", 200, b"text"),
    )
    library = mode.library(transport, MAX_REDIRECTS=1)
    stream  = mode.run(lambda: library.books.text(1))
    assert isinstance(stream, mode.stream)
    assert [opened.closed for opened in transport.streams] == [True, False]


class Finding(Resource[dict]):
    @operation.get("/found", status=302)
    def found(self) -> Response: ...

    @operation.get("/other", status=303)
    def other(self) -> Response: ...


class AsyncFinding(AsyncResource[dict]):
    @operation.get("/found", status=302)
    async def found(self) -> Response: ...

    @operation.get("/other", status=303)
    async def other(self) -> Response: ...


@pytest.mark.parametrize("name, status", [("found", 302), ("other", 303)])
def test_a_redirect_an_operation_accepts_is_returned(mode, name, status):
    mounted   = Finding if mode is BLOCKING else AsyncFinding
    transport = mode.mock(moved("/elsewhere", status, f"/{name}"))
    library   = mode.library(transport, MAX_REDIRECTS=5, finding=mounted_as(mounted))
    reply     = mode.run(getattr(library.finding, name))
    assert (reply.status_code, len(transport.calls)) == (status, 1)
    assert reply.headers["location"] == "/elsewhere"


def test_a_key_in_a_link_is_not_sent_twice(mode):
    transport = mode.mock(
        moved("/books/2?page=2&key=K"), Route.json("GET", "/books/2", {"id": 2}),
        routes=[OK],
    )
    library = mode.library(
        transport, {"auth": ApiKeyAuth("K", "key", "query")}, MAX_REDIRECTS=1,
    )
    mode.run(lambda: library.books.get(1))
    assert transport.last.query == (("page", "2"), ("key", "K"))
    mode.run(lambda: library.follow(f"{HOST}/books/1?key=K", dict))
    assert transport.last.query == (("key", "K"),)


# ── Idempotency Keys ─────────────────────────────────────────────────────────

class Payments(Resource[dict]):
    @operation.post("/pay")
    def pay(
        self, key: Annotated[str | None, Header("idempotency-key")] = None,
    ) -> dict: ...

    @operation.post("/pay", headers={"idempotency-key": "k"})
    def fixed_key(self) -> dict: ...


class AsyncPayments(AsyncResource[dict]):
    @operation.post("/pay")
    async def pay(
        self, key: Annotated[str | None, Header("idempotency-key")] = None,
    ) -> dict: ...

    @operation.post("/pay", headers={"idempotency-key": "k"})
    async def fixed_key(self) -> dict: ...


@pytest.mark.parametrize("call, attributes", [
    (lambda api: api.payments.pay("k"), {}),
    (lambda api: api.payments.fixed_key(), {}),
    (lambda api: api.request(
        "POST", "/pay", dict, headers={"idempotency-key": "k"},
    ), {}),
    (lambda api: api.request("POST", "/pay", dict, options=RequestOptions(
        headers={"idempotency-key": "k"},
    )), {}),
    (lambda api: api.payments.pay(), {"HEADERS": {"idempotency-key": "k"}}),
])
def test_a_callers_own_idempotency_key_is_kept(mode, clock, call, attributes):
    paid      = Route.json("POST", "/pay", {})
    transport = mode.mock(Route.json("POST", "/pay", {}, 503), paid)
    library   = mode.library(
        transport,
        {"retry": POLICY},
        IDEMPOTENCY_HEADER = "Idempotency-Key",
        payments           = mounted_as(
            Payments if mode is BLOCKING else AsyncPayments,
        ),
        **attributes,
    )
    mode.run(lambda: call(library))
    sent = [
        [value for name, value in made.headers.items()
         if name.lower() == "idempotency-key"]
        for made in transport.calls
    ]
    assert sent == [["k"], ["k"]]


@pytest.mark.parametrize("call, attributes", [
    (lambda api: api.request("POST", "/pay", dict, options=RequestOptions(
        idempotency_key="",
    )), {}),
    (lambda api: api.request("POST", "/pay", dict, options=RequestOptions(
        headers={"idempotency-key": ""},
    )), {}),
    (lambda api: api.request(
        "POST", "/pay", dict, headers={"Idempotency-Key": ""},
    ), {}),
    (lambda api: api.payments.pay(), {"HEADERS": {"idempotency-key": ""}}),
    (lambda api: api.request("GET", "/pay", dict, options=RequestOptions(
        idempotency_key="",
    )), {}),
])
def test_an_empty_idempotency_key_is_refused(mode, call, attributes):
    transport = mode.mock()
    library   = mode.library(
        transport,
        IDEMPOTENCY_HEADER = "Idempotency-Key",
        payments           = mounted_as(
            Payments if mode is BLOCKING else AsyncPayments,
        ),
        **attributes,
    )
    with pytest.raises(RequestValidationError, match="Idempotency-Key is empty"):
        mode.run(lambda: call(library))
    assert transport.calls == []


# ── Revalidation ─────────────────────────────────────────────────────────────

TAGGED    = Route.json("GET", "/books/1", {"id": 1}, headers={"ETag": '"a"'})
UNCHANGED = Route("GET", "/books/1", 304, b"", {"X-Page": "2"})


def test_a_stored_body_answers_a_304_with_the_new_headers(mode):
    transport = mode.mock(TAGGED, UNCHANGED)
    library   = mode.library(transport, {"cache": MemoryCache()})
    first, second = (
        mode.run(lambda: library.request("GET", "/books/1", Response))
        for _ in range(2)
    )
    assert transport.last.headers == {"If-None-Match": '"a"'}
    assert (second.status_code, second.content) == (200, first.content)
    assert (second.headers["etag"], second.headers["x-page"]) == ('"a"', "2")
    assert second.request.headers == transport.last.headers


def test_a_changed_body_replaces_the_stored_one(mode):
    changed = Route.json("GET", "/books/1", {"id": 2}, headers={"ETag": '"b"'})
    library = mode.library(
        mode.mock(TAGGED, changed, UNCHANGED), {"cache": MemoryCache()},
    )
    ids = [mode.run(lambda: library.books.get(1)).id for _ in range(3)]
    assert ids == [1, 2, 2]
    assert library.transport.last.headers == {"If-None-Match": '"b"'}


@pytest.mark.parametrize("answer, method", [
    (OK, "GET"),
    (Route.json("GET", "/books/1", {}, 203, {"ETag": '"a"'}), "GET"),
    (Route.json("POST", "/books/1", {}, 200, {"ETag": '"a"'}), "POST"),
    (Route.json("HEAD", "/books/1", {}, 200, {"ETag": '"a"'}), "HEAD"),
    (Route.json("DELETE", "/books/1", {}, 200, {"ETag": '"a"'}), "DELETE"),
])
def test_only_a_tagged_200_to_a_get_is_stored(mode, answer, method):
    cache   = MemoryCache()
    library = mode.library(mode.mock(answer), {"cache": cache})
    mode.run(lambda: library.request(method, "/books/1", Response))
    assert len(cache) == 0


def test_a_failure_is_not_answered_with_the_stored_body(mode):
    library = mode.library(mode.mock(TAGGED, BUSY), {"cache": MemoryCache()})
    mode.run(lambda: library.books.get(1))
    with pytest.raises(InternalServerError):
        mode.run(lambda: library.books.get(1))


def test_a_304_nobody_asked_for_is_not_a_stored_body(mode):
    library = mode.library(mode.mock(UNCHANGED), {"cache": MemoryCache()})
    with pytest.raises(HTTPStatusError) as caught:
        mode.run(lambda: library.books.get(1))
    assert caught.value.status_code == 304


def test_a_callers_own_validator_and_a_stream_bypass_the_store(mode):
    cache   = MemoryCache()
    tagged  = Route("GET", "/books/1/text", 200, b"x", {"ETag": '"a"'})
    library = mode.library(mode.mock(TAGGED, tagged), {"cache": cache})
    mode.run(lambda: library.request(
        "GET", "/books/1", Book, headers={"if-none-match": '"z"'},
    ))
    mode.read(lambda: library.books.text(1))
    assert len(cache) == 0


def test_two_credentials_never_share_a_stored_body(mode):
    cache = MemoryCache()
    for token in ("ada", "bob"):
        transport = mode.mock(TAGGED)
        library   = mode.library(
            transport, {"cache": cache, "auth": BearerAuth(token)},
        )
        mode.run(lambda: library.books.get(1))
        assert "If-None-Match" not in transport.last.headers
    assert len(cache) == 2


class Failing(MemoryCache):
    """A store whose disk is full, or whose file is locked."""

    def __init__(self, broken):
        super().__init__()
        self.broken = broken

    def get(self, key):
        if self.broken == "get":
            raise OSError("locked")
        return super().get(key)

    def set(self, key, value, ttl=None):
        if self.broken == "set":
            raise OSError("full")
        super().set(key, value, ttl)


@pytest.mark.parametrize("broken", ["get", "set"])
def test_a_failing_store_does_not_lose_a_response(mode, broken, caplog):
    library = mode.library(mode.mock(TAGGED), {"cache": Failing(broken)})
    assert mode.run(lambda: library.books.get(1)).id == 1
    assert "OSError" in caplog.text
    assert "locked" not in caplog.text and "full" not in caplog.text
