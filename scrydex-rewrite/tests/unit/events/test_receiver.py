"""The listener, over a real socket on this machine."""
from __future__ import annotations
from typing import TYPE_CHECKING
from contextlib import asynccontextmanager
import asyncio
import json

import pytest

from scrydex.events import WebhookReceiver, receiver as module

from support.deliveries import SECRET, delivery, sign

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from scrydex.events import Event


PATH = "/scrydex"
BODY = delivery()


class Port:
    """A receiver being served, and the events it passed on."""

    def __init__(self) -> None:
        self.receiver = WebhookReceiver(SECRET, PATH, self.dispatch)
        self.events:  list[str] = []
        self.release = asyncio.Event()
        self.release.set()
        self.number  = 0

    async def dispatch(self, event: Event) -> None:
        """Record an event, once released."""
        await self.release.wait()
        self.events.append(event.id)

    async def send(self, raw: bytes) -> bytes:
        """Send bytes as they are, and return the whole answer."""
        reader, writer = await asyncio.open_connection("127.0.0.1", self.number)
        writer.write(raw)
        try:
            async with asyncio.timeout(5):
                return await reader.read()
        except ConnectionError:
            return b""
        finally:
            writer.close()

    async def post(
        self, body: bytes, path: str = PATH, method: str = "POST",
        **headers: str,
    ) -> int:
        """Send a signed delivery, and return the status it got."""
        fields = {
            "Host":           "localhost",
            "Content-Length": str(len(body)),
            **sign(body),
            **{name.replace("_", "-"): v for name, v in headers.items()},
        }
        head   = "".join(f"{name}: {v}\r\n" for name, v in fields.items())
        answer = await self.send(
            f"{method} {path} HTTP/1.1\r\n{head}\r\n".encode("latin-1") + body,
        )
        return int(answer.split()[1]) if answer else 0

    async def settle(self) -> None:
        """Wait for the handlers that are running."""
        await asyncio.gather(*self.receiver._handling)


@asynccontextmanager
async def listening() -> AsyncIterator[Port]:
    """Serve a receiver on a free port."""
    started, port = asyncio.Event(), Port()
    start_server  = asyncio.start_server

    async def listen(*args, **options):
        server      = await start_server(*args, **options)
        port.number = server.sockets[0].getsockname()[1]
        started.set()
        return server

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(asyncio, "start_server", listen)
        task = asyncio.create_task(port.receiver.serve("127.0.0.1", 0))
        await asyncio.wait_for(started.wait(), 5)
    try:
        yield port
    finally:
        port.release.set()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task


# ── Deliveries ───────────────────────────────────────────────────────────────

async def test_a_delivery_is_answered_and_passed_on():
    async with listening() as port:
        for path in (PATH, f"{PATH}/", f"{PATH}?source=x"):
            assert await port.post(delivery(id=path), path) == 200
        await port.settle()
        assert port.events == [PATH, f"{PATH}/", f"{PATH}?source=x"]


async def test_a_slow_handler_does_not_delay_the_answer():
    async with listening() as port:
        port.release.clear()
        assert await port.post(BODY) == 200
        assert port.events == []
    # Leaving waited for it.
    assert port.events == ["evt_1"]


async def test_a_repeated_delivery_runs_once(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(module, "SEEN_LIMIT", 2)
    async with listening() as port:
        for id in ("a", "a", "b", "a", "c", "b", "a"):
            assert await port.post(delivery(id=id)) == 200
        await port.settle()
        # `a` was forgotten when `c` came.
        assert port.events == ["a", "b", "c", "a"]


async def test_an_event_runs_though_the_peer_left_before_its_answer():
    # SDK-19: it counted as seen and never ran, and no repeat ran either.
    ran = []

    async def dispatch(event):
        ran.append(event.id)

    class Gone:
        def write(self, data): ...
        def close(self): ...
        async def drain(self):
            raise ConnectionResetError
        async def wait_closed(self): ...

    receiver = WebhookReceiver(SECRET, PATH, dispatch)
    reader   = asyncio.StreamReader()
    [(name, value)] = sign(BODY).items()
    reader.feed_data(
        f"POST {PATH} HTTP/1.1\r\n{name}: {value}\r\n"
        f"Content-Length: {len(BODY)}\r\n\r\n".encode() + BODY,
    )
    await receiver._handle(reader, Gone())
    await asyncio.sleep(0)
    assert ran == ["evt_1"]


async def test_a_failure_to_handle_is_logged(caplog: pytest.LogCaptureFixture):
    async with listening() as port:
        async def broken(event):
            raise RuntimeError("database is locked")

        port.receiver._dispatch = broken
        assert await port.post(BODY) == 200
        await port.settle()
    assert "could not handle event evt_1" in caplog.text


# ── What is refused ──────────────────────────────────────────────────────────

async def test_what_is_not_a_delivery_is_refused():
    big = json.dumps({"id": "x" * 65_536, "name": "x"}).encode()
    async with listening() as port:
        assert await port.post(BODY, "/admin") == 404
        assert await port.post(BODY, method="GET") == 405
        assert await port.post(BODY, X_Scrydex_Signature="t=1,v1=x") == 401
        assert await port.post(BODY, X_Scrydex_Signature="t=1,v1=é") == 401
        assert await port.post(b"{}") == 400
        assert await port.post(big) == 413
        # SDK-08: a negative length got no answer.
        for length in ("-1", "abc", "1_0", "+5", ""):
            assert await port.post(BODY, Content_Length=length) == 400
        assert await port.post(BODY, Content_Length="9" * 5_000) == 413
        assert b" 411 " in await port.send(b"POST /scrydex HTTP/1.1\r\n\r\n")
        assert b" 400 " in await port.send(b"nonsense\r\n\r\n")
        assert port.events == []


@pytest.mark.parametrize("head", [
    # SDK-09: a line over 64 KiB got no answer.
    b"X: " + b"x" * 70_000,
    b"X: x\r\n" * 5_000,
])
async def test_long_headers_are_refused(head: bytes):
    async with listening() as port:
        answer = await port.send(b"POST /admin HTTP/1.1\r\n" + head + b"\r\n\r\n")
        # The rest is never read, so the peer may see a reset instead.
        assert answer == b"" or b" 431 " in answer
        assert await port.post(BODY) == 200


async def test_the_body_of_another_route_is_not_read():
    async with listening() as port:
        answer = await port.send(
            b"POST /admin HTTP/1.1\r\nContent-Length: 60000\r\n\r\n",
        )
        assert b" 404 " in answer


async def test_a_silent_peer_is_dropped(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(module, "READ_TIMEOUT", 0.1)
    async with listening() as port:
        assert await port.send(b"POST /scrydex HTTP/1.1\r\n") == b""
        assert await port.post(BODY) == 200


async def test_only_so_many_connections_are_read_at_once(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(module, "MAX_CONNECTIONS", 2)
    async with listening() as port, asyncio.timeout(5):
        held = [
            await asyncio.open_connection("127.0.0.1", port.number)
            for _ in range(2)
        ]
        while len(port.receiver._reading) < 2:
            await asyncio.sleep(0.01)
        assert await port.post(BODY) == 0

        for _, writer in held:
            writer.close()
        while port.receiver._reading:
            await asyncio.sleep(0.01)
        assert await port.post(BODY) == 200
