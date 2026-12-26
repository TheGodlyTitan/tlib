"""Covers a deadline that ends a call whatever the server is doing.

Each server here sends its answer a byte at a time, for far longer than the
deadline, and never leaves a gap long enough for a read to time out.
"""
from __future__ import annotations
from contextlib import contextmanager
from threading import Event, Thread
import asyncio
import socket
import time

import pytest

from endpoint import (
    DeadlineExceededError,
    EndpointTimeoutError,
    HTTPStatusError,
    RequestOptions,
    RetryPolicy,
    AsyncStream,
    Response,
    Stream,
)
from endpoint.engine.limits import run_until

from library import AWAITED, BLOCKING
from loopback import LoopbackServer


SIZE = 80
"""Bytes in each body, one every 0.02 seconds."""

HEAD = b"HTTP/1.1 %d X\r\nContent-Length: 80\r\n\r\n"


@contextmanager
def trickling(status=200, slow_head=False):
    """Serve one endless answer, and yield its URL and what ends it."""
    stop   = Event()
    server = socket.create_server(("127.0.0.1", 0))

    def answer(connection):
        with connection:
            try:
                connection.recv(65536)
                head = HEAD % status
                if not slow_head:
                    connection.sendall(head)
                for byte in (head if slow_head else b"x" * SIZE):
                    if stop.wait(0.02):
                        return
                    connection.sendall(bytes([byte]))
            except OSError:
                return

    def accept():
        while True:
            try:
                connection, _ = server.accept()
            except OSError:
                return
            Thread(target=answer, args=(connection,), daemon=True).start()

    Thread(target=accept, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.getsockname()[1]}"
    finally:
        stop.set()
        server.close()


def fetch(mode, url, response, path="/", **settings):
    """Return the seconds one call took and what it raised or returned."""
    def outcome(call):
        started = time.monotonic()
        try:
            found = call()
        except Exception as exc:
            found = exc
        return time.monotonic() - started, found

    if mode is BLOCKING:
        with mode.client(host=url, **settings) as api:
            return outcome(lambda: api.request("GET", path, response))

    async def go():
        async with mode.client(host=url, **settings) as api:
            return await api.request("GET", path, response)
    return outcome(lambda: asyncio.run(go()))


@pytest.mark.parametrize("settings", [
    {"timeout": 0.2}, {}, {"retry": RetryPolicy(base_delay=0.0)},
], ids=["timeout", "alone", "retry"])
def test_a_body_that_trickles_in_ends_at_the_deadline(mode, settings):
    with trickling() as url:
        taken, found = fetch(mode, url, str, deadline=0.3, **settings)
    assert isinstance(found, DeadlineExceededError)
    assert 0.29 <= taken < 2


def test_the_body_of_a_refused_stream_ends_at_the_deadline(mode):
    kind = Stream if mode is BLOCKING else AsyncStream
    with trickling(status=500) as url:
        taken, found = fetch(mode, url, kind, deadline=0.3)
    assert isinstance(found, DeadlineExceededError)
    assert taken < 2


def test_headers_that_trickle_in_end_an_awaited_call():
    with trickling(slow_head=True) as url:
        taken, found = fetch(AWAITED, url, str, deadline=0.3)
    assert isinstance(found, DeadlineExceededError)
    assert taken < 0.7


def test_an_accepted_stream_is_not_cut_at_the_deadline(mode):
    async def read(url):
        async with mode.client(host=url, deadline=0.2) as api:
            stream = await api.request("GET", "/", AsyncStream)
            return len((await stream.read()).content)

    with trickling() as url:
        if mode is AWAITED:
            # Longer than the deadline, and to its end.
            assert asyncio.run(read(url)) == SIZE
        else:
            with mode.client(host=url, deadline=0.2) as api:
                whole = api.request("GET", "/", Stream).read()
                assert len(whole.content) == SIZE


def test_a_response_under_a_deadline_keeps_its_body_and_time(mode):
    with LoopbackServer() as server:
        _, whole = fetch(mode, server.url, Response, "/gzip", deadline=5)
        _, wrong = fetch(mode, server.url, str, "/status/404", deadline=5)
    assert whole.json() == {"gzipped": True} == whole.raw.json()
    assert whole.elapsed is not None
    assert isinstance(wrong, HTTPStatusError)


def test_a_transport_of_your_own_is_ended_too():
    class Stuck:
        async def send(self, request):
            await asyncio.sleep(30)

        async def close(self):
            pass

    async def go():
        api = AWAITED.client(transport=Stuck())
        await api.request(
            "GET", "/", str, options=RequestOptions(deadline=0.05),
        )

    with pytest.raises(DeadlineExceededError):
        asyncio.run(go())


def test_a_timeout_the_action_raises_is_left_as_it_is():
    async def fail():
        raise TimeoutError("its own")

    async def go():
        await run_until(fail, time.monotonic() + 30)

    with pytest.raises(TimeoutError, match="its own") as caught:
        asyncio.run(go())
    assert not isinstance(caught.value, EndpointTimeoutError)


def test_a_cancelled_call_is_cancelled_and_not_timed_out():
    async def go():
        waiting = asyncio.ensure_future(
            run_until(lambda: asyncio.sleep(30), time.monotonic() + 30),
        )
        await asyncio.sleep(0)
        waiting.cancel()
        with pytest.raises(asyncio.CancelledError):
            await waiting

    asyncio.run(go())
