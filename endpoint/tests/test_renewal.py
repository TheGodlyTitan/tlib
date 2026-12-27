"""Covers credentials renewed after a 401, in both modes."""
from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Thread
from functools import partial
import asyncio

import pytest

from endpoint import (
    AuthenticationError,
    ConfigurationError,
    RenewableAuth,
    RetryPolicy,
    BearerAuth,
    Response,
)
from endpoint.testing import Route

from library import AWAITED, BLOCKING


REFUSED = Route.json("GET", "/books/1", {"code": "expired"}, 401)
OK      = Route.json("GET", "/books/1", {"id": 1})


class Token:
    """Credentials whose token is a number, raised at each renewal."""

    def __init__(self, renews=True):
        self.number  = 0
        self.renews  = renews
        self.refused = []

    def apply(self, request):
        return request.with_headers({"Authorization": f"Bearer {self.number}"})

    def refresh(self, response):
        self.refused.append(response)
        if self.renews:
            self.number += 1
        return self.renews


class AsyncToken(Token):
    """The same, renewed by a coroutine."""

    async def refresh(self, response):
        await asyncio.sleep(0)
        return super().refresh(response)


def sent_tokens(transport):
    return [call.headers.get("Authorization") for call in transport.calls]


@pytest.fixture(params=["plain", "awaited"])
def token(request, mode):
    if request.param == "plain":
        return Token
    if mode is BLOCKING:
        pytest.skip("a blocking client cannot await")
    return AsyncToken


def test_a_refused_call_is_sent_again_with_what_was_renewed(mode, token):
    auth      = token()
    transport = mode.mock(REFUSED, OK)
    library   = mode.library(transport, {"auth": auth})
    assert mode.run(lambda: library.books.get(1)).id == 1
    assert sent_tokens(transport) == ["Bearer 0", "Bearer 1"]
    assert auth.refused[0].json() == {"code": "expired"}
    assert isinstance(auth, RenewableAuth)
    assert not isinstance(BearerAuth("t"), RenewableAuth)


@pytest.mark.parametrize("renews, attempts", [(True, 2), (False, 1)])
def test_a_call_still_refused_raises_after_one_renewal(mode, renews, attempts):
    auth      = Token(renews)
    transport = mode.mock(routes=[REFUSED])
    library   = mode.library(
        transport, {"auth": auth, "retry": RetryPolicy(base_delay=0.0)},
    )
    with pytest.raises(AuthenticationError) as caught:
        mode.run(lambda: library.books.get(1))
    assert caught.value.body == {"code": "expired"}
    assert (len(transport.calls), len(auth.refused)) == (attempts, 1)


def test_each_expiry_renews_again(mode):
    auth      = Token()
    transport = mode.mock(REFUSED, OK, REFUSED, OK)
    library   = mode.library(transport, {"auth": auth})
    for _ in range(2):
        assert mode.run(lambda: library.books.get(1)).id == 1
    assert sent_tokens(transport) == [
        "Bearer 0", "Bearer 1", "Bearer 1", "Bearer 2",
    ]


def test_on_request_sees_the_resend_after_a_renewal(mode):
    seen    = []
    library = mode.library(
        mode.mock(REFUSED, OK), {"auth": Token(), "on_request": seen.append},
    )
    mode.run(lambda: library.books.get(1))
    assert len(seen) == 2


def test_a_mutation_refused_is_sent_again(mode):
    transport = mode.mock(
        Route("POST", "/books", 401), Route.json("POST", "/books", {"id": 1}),
    )
    library = mode.library(transport, {"auth": Token()})
    mode.run(lambda: library.request("POST", "/books", dict, body={"id": 1}))
    assert [call.json() for call in transport.calls] == [{"id": 1}] * 2


def test_an_open_file_is_not_sent_again(mode, tmp_path):
    path = tmp_path / "scan"
    path.write_bytes(b"x")
    auth    = Token()
    library = mode.library(
        mode.mock(routes=[Route("POST", "/books", 401)]), {"auth": auth},
    )
    with path.open("rb") as file, pytest.raises(AuthenticationError):
        mode.run(lambda: library.request(
            "POST", "/books", dict, body={"scan": file},
            media_type="multipart/form-data",
        ))
    assert auth.refused == []


def test_a_401_after_an_upload_was_redirected_to_a_get_renews(mode):
    # The body was sent once and is gone, but the GET after it has none.
    transport = mode.mock(
        Route("POST", "/up", 303, headers={"Location": "/books/1"}),
        REFUSED, OK,
    )
    library = mode.library(transport, {"auth": Token()}, MAX_REDIRECTS=1)
    found   = mode.run(lambda: library.request(
        "POST", "/up", dict, body=iter([b"x"]), media_type="text/plain",
    ))
    assert found == {"id": 1}
    assert [call.method for call in transport.calls] == ["POST", "GET", "GET"]
    assert sent_tokens(transport) == ["Bearer 0", "Bearer 0", "Bearer 1"]


def test_a_401_from_another_origin_renews_nothing(mode):
    auth      = Token()
    transport = mode.mock(
        Route("GET", "/books/1", 302, b"", {"Location": "https://cdn.test/x"}),
        routes=[Route("GET", "/x", 401)],
    )
    library = mode.library(transport, {"auth": auth}, MAX_REDIRECTS=1)
    with pytest.raises(AuthenticationError):
        mode.run(lambda: library.books.get(1))
    with pytest.raises(AuthenticationError):
        mode.run(lambda: library.follow("https://cdn.test/x", dict))
    assert auth.refused == []


@pytest.mark.parametrize("renews", [True, False])
def test_a_refused_stream_is_closed_and_opened_again(mode, renews):
    refused   = Route.json("GET", "/books/1/text", {"code": "expired"}, 401)
    transport = mode.mock(refused, Route("GET", "/books/1/text", 200, b"text"))
    library   = mode.library(transport, {"auth": Token(renews)})
    if renews:
        assert mode.read(lambda: library.books.text(1)) == b"text"
    else:
        with pytest.raises(AuthenticationError) as caught:
            mode.run(lambda: library.books.text(1))
        assert caught.value.body == {"code": "expired"}
    assert all(stream.closed for stream in transport.streams)


def test_what_a_renewal_raises_reaches_the_caller_and_locks_nothing(mode):
    class Broken(Token):
        def refresh(self, response):
            super().refresh(response)
            if len(self.refused) == 1:
                raise ConnectionError("no token")
            return True

    library = mode.library(mode.mock(REFUSED, REFUSED, OK), {"auth": Broken()})
    with pytest.raises(ConnectionError):
        mode.run(lambda: library.books.get(1))
    assert mode.run(lambda: library.books.get(1)).id == 1


def test_an_interrupted_renewal_releases_the_lock():
    class Interrupted(Token):
        def refresh(self, response):
            if not self.refused:
                self.refused.append(response)
                raise KeyboardInterrupt
            return super().refresh(response)

    library = BLOCKING.library(
        BLOCKING.mock(REFUSED, REFUSED, OK), {"auth": Interrupted()},
    )
    # `caught` keeps the traceback, and what it holds, alive.
    with pytest.raises(KeyboardInterrupt) as caught:
        library.books.get(1)
    # A daemon, so a lock left held fails the test and does not hang the run.
    books  = []
    second = Thread(target=lambda: books.append(library.books.get(1)), daemon=True)
    second.start()
    second.join(5)
    assert [book.id for book in books] == [1]
    assert caught.type is KeyboardInterrupt


def test_a_renewal_refused_through_the_same_client_does_not_hang(mode):
    class Nested(Token):
        def refresh(self, response):
            return library.request("GET", "/token", Response)

    class AsyncNested(Token):
        async def refresh(self, response):
            return await library.request("GET", "/token", Response)

    transport = mode.mock(routes=[REFUSED, Route("GET", "/token", 401)])
    auth      = Nested() if mode is BLOCKING else AsyncNested()
    library   = mode.library(transport, {"auth": auth})
    with pytest.raises(AuthenticationError):
        mode.run(lambda: library.books.get(1))
    assert transport.paths() == ["/books/1", "/token"]


def finishes(call):
    """Return whether `call` ends in time, on a thread that may be left."""
    thread = Thread(target=call, daemon=True)
    thread.start()
    thread.join(5)
    return not thread.is_alive()


def test_two_clients_renewing_through_each_other_do_not_hang():
    class Through(Token):
        def refresh(self, response):
            return self.other.request("GET", "/books/1", Response) is not None

    a, b = Through(), Through()
    first, second = (
        BLOCKING.library(BLOCKING.mock(routes=[REFUSED]), {"auth": auth})
        for auth in (a, b)
    )
    a.other, b.other = second, first

    def call():
        with pytest.raises(AuthenticationError):
            first.books.get(1)

    assert finishes(call)


def test_a_blocking_client_refuses_an_awaited_renewal():
    class Returning(AsyncToken):
        def refresh(self, response):
            return super().refresh(response)

    library = BLOCKING.library(
        BLOCKING.mock(routes=[REFUSED]), {"auth": Returning()},
    )
    with pytest.raises(ConfigurationError, match="cannot await"):
        library.books.get(1)


def test_an_awaited_refresh_is_refused_when_a_blocking_client_is_made():
    with pytest.raises(ConfigurationError, match="cannot await"):
        BLOCKING.library(BLOCKING.mock(), {"auth": AsyncToken()})
    AWAITED.library(AWAITED.mock(), {"auth": AsyncToken()})


async def later(*args):
    pass


class Later:
    async def __call__(self, *args):
        pass


class AsyncApply:
    async def apply(self, request):
        return request


@pytest.mark.parametrize("options", [
    {"auth": AsyncApply()},
    {"on_request": later},
    {"on_request": partial(later)},
    {"on_response": later},
    {"on_response": Later()},
    {"on_response": 1},
])
def test_a_function_that_is_never_awaited_is_refused(mode, options):
    with pytest.raises(ConfigurationError, match="def"):
        mode.library(mode.mock(), options)


# ── Several Calls At Once ────────────────────────────────────────────────────

def test_threads_refused_together_renew_once():
    auth    = Token()
    refused = Barrier(4, timeout=10)

    def answer(request):
        if request.headers["Authorization"] == "Bearer 0":
            refused.wait()
            return Response(401, request=request)
        return Response(200, {}, b'{"id": 1}', request)

    transport = BLOCKING.transport(fallback=answer)
    library   = BLOCKING.library(transport, {"auth": auth})
    with ThreadPoolExecutor(4) as pool:
        books = list(pool.map(library.books.get, range(4)))
    assert len(books) == 4
    assert (auth.number, len(auth.refused)) == (1, 1)


def test_tasks_refused_together_renew_once_and_one_may_be_cancelled():
    class Slow(AsyncToken):
        async def refresh(self, response):
            started.set()
            await released.wait()
            return await super().refresh(response)

    def answer(request):
        old = request.headers["Authorization"] == "Bearer 0"
        return Response(401 if old else 200, {}, b'{"id": 1}', request)

    async def go():
        tasks = [asyncio.create_task(library.books.get(1)) for _ in range(4)]
        await started.wait()
        tasks[0].cancel()       # The one renewing, so another must take over.
        await asyncio.sleep(0)
        released.set()
        return await asyncio.gather(*tasks, return_exceptions=True)

    started, released = asyncio.Event(), asyncio.Event()
    auth    = Slow()
    library = AWAITED.library(
        AWAITED.transport(fallback=answer), {"auth": auth},
    )
    first, *others = asyncio.run(go())
    assert isinstance(first, asyncio.CancelledError)
    assert [book.id for book in others] == [1, 1, 1]
    assert (auth.number, len(auth.refused)) == (1, 1)
