"""The image client over real sockets, from a server on this machine.

A mock transport holds a whole answer before the client sees it, so what is
read off the wire, and what inflates it, can only be measured here.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from contextlib import asynccontextmanager
import tracemalloc
import asyncio
import gzip

import pytest
import httpx2

from endpoint import AsyncHTTPXTransport

from scrydex.config import ImagesConfig
from scrydex.errors import (
    ConnectionFailedError,
    LibraryError,
    ImageError,
)
from scrydex.images import (
    MAX_IMAGE_BYTES,
    MAX_REDIRECTS,
    ImageClient,
    IMAGE_HOST,
)

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path


URL = f"https://{IMAGE_HOST}/pokemon/me1-1/large"

PNG = b"\x89PNG\r\n\x1a\n" + b"unit"

IMAGE_HEAD = b"HTTP/1.1 200 OK\r\nContent-Type: image/png\r\n"


class ImageServer:
    """Answers each path from `answers`, on this machine.

    An answer is its head, without the blank line, and its body. A body of
    `None` never ends: `chunk` is sent every `pause` seconds.
    """

    def __init__(self, answers: dict[str, tuple[bytes, bytes | None]]) -> None:
        self.answers = answers
        self.heads: list[bytes] = []
        self.chunk = b"x" * 65536
        self.pause = 0.001
        self.sent  = 0
        self.open  = 0

    async def serve(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
    ) -> None:
        """Answer one request, then close the connection."""
        self.open += 1
        try:
            request = await reader.readuntil(b"\r\n\r\n")
            self.heads.append(request)
            target     = request.split()[1].decode()
            head, body = self.answers[target.partition("?")[0]]
            writer.write(head + b"Connection: close\r\n\r\n" + (body or b""))
            await writer.drain()
            while body is None:
                writer.write(self.chunk)
                await writer.drain()
                self.sent += len(self.chunk)
                await asyncio.sleep(self.pause)
        except ConnectionError:
            pass
        finally:
            self.open -= 1
            writer.close()

    async def hung_up(self) -> None:
        """Wait until the client has closed every connection."""
        async with asyncio.timeout(5):
            while self.open:
                await asyncio.sleep(0.01)


class LocalRoute(httpx2.AsyncBaseTransport):
    """Sends every request to one port on this machine."""

    def __init__(self, port: int) -> None:
        self.port  = port
        self.inner = httpx2.AsyncHTTPTransport()

    async def handle_async_request(self, request: httpx2.Request) -> httpx2.Response:
        request.url = request.url.copy_with(
            scheme="http", host="127.0.0.1", port=self.port,
        )
        return await self.inner.handle_async_request(request)

    async def aclose(self) -> None:
        await self.inner.aclose()


@asynccontextmanager
async def serving(
    folder:  Path,
    server:  ImageServer,
    timeout: float = 30.0,
    **options: object,
) -> AsyncIterator[ImageClient]:
    """Yield a client caching into `folder`, answered by `server`.

    Further options go to HTTPX's client.
    """
    listener  = await asyncio.start_server(server.serve, "127.0.0.1", 0)
    port      = listener.sockets[0].getsockname()[1]
    transport = AsyncHTTPXTransport(transport=LocalRoute(port), **options)
    config    = ImagesConfig(directory=folder, timeout=timeout)
    built     = ImageClient(config, transport=transport)
    try:
        yield built
    finally:
        await built.aclose()
        await transport.close()
        listener.close()


# ── Endless Bodies ───────────────────────────────────────────────────────────

@pytest.mark.parametrize(("status", "location", "requests"), [
    (404, None,                             1),
    (500, None,                             1),
    (206, None,                             1),
    (302, None,                             1),
    (302, f"ftp://{IMAGE_HOST}/a/b/c",      1),
    (302, f"https://{IMAGE_HOST}:x/a/b/c",  1),
    (302, "/pokemon/me1-1/large",           MAX_REDIRECTS + 1),
])
async def test_an_endless_failed_body_is_not_read(
    tmp_path, status, location, requests,
):
    head = b"HTTP/1.1 %d No\r\nContent-Type: image/png\r\n" % status
    if location is not None:
        head += b"Location: %s\r\n" % location.encode()
    server = ImageServer({"/pokemon/me1-1/large": (head, None)})

    async with serving(tmp_path, server) as built:
        with pytest.raises(ImageError) as raised:
            await asyncio.wait_for(built.get_bytes(URL), 5)
        await server.hung_up()

    assert str(raised.value) == f"image host answered {status} for {URL}"
    assert raised.value.status_code == status
    assert raised.value.url == URL
    assert len(server.heads) == requests
    # What the sockets buffer, and nothing near the cap.
    assert server.sent < MAX_IMAGE_BYTES / 2


async def test_a_redirect_is_followed_without_reading_its_body(tmp_path):
    head   = b"HTTP/1.1 302 Found\r\nLocation: /pokemon/me1-1/other\r\n"
    server = ImageServer({
        "/pokemon/me1-1/large": (head, None),
        "/pokemon/me1-1/other": (IMAGE_HEAD, PNG),
    })

    async with serving(tmp_path, server) as built:
        assert await asyncio.wait_for(built.get_bytes(URL), 5) == PNG
        await server.hung_up()


async def test_an_endless_image_stops_at_the_cap(tmp_path, monkeypatch):
    monkeypatch.setattr("scrydex.images.session.MAX_IMAGE_BYTES", 1024 * 1024)
    server = ImageServer({"/pokemon/me1-1/large": (IMAGE_HEAD, None)})

    async with serving(tmp_path, server) as built:
        with pytest.raises(ImageError, match="over 1048576 bytes"):
            await asyncio.wait_for(built.get_bytes(URL), 10)


# ── Compressed Bodies ────────────────────────────────────────────────────────

async def test_a_compressed_image_is_refused_and_never_inflated(tmp_path):
    body   = gzip.compress(bytes(2 * MAX_IMAGE_BYTES))
    head   = IMAGE_HEAD + b"Content-Encoding: gzip\r\n"
    server = ImageServer({"/pokemon/me1-1/large": (head, body)})

    async with serving(tmp_path, server) as built:
        tracemalloc.start()
        try:
            with pytest.raises(ImageError, match="gzip") as raised:
                await built.get_bytes(URL)
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()

    assert raised.value.status_code == 200
    assert raised.value.url == URL
    assert len(body) < 100_000
    assert peak < 4 * 1024 * 1024


async def test_an_uncompressed_image_is_asked_for_and_taken(tmp_path):
    head   = IMAGE_HEAD + b"Content-Encoding: Identity\r\n"
    server = ImageServer({"/pokemon/me1-1/large": (head, PNG)})

    async with serving(tmp_path, server) as built:
        assert await built.get_bytes(URL) == PNG

    sent = server.heads[0].lower().split(b"\r\n")
    assert [line for line in sent if line.startswith(b"accept-encoding")] == [
        b"accept-encoding: identity",
    ]


# ── Time ─────────────────────────────────────────────────────────────────────

def dripping() -> ImageServer:
    """Return a server whose image arrives a byte at a time, forever."""
    server       = ImageServer({"/pokemon/me1-1/large": (IMAGE_HEAD, None)})
    server.chunk = b"x"
    server.pause = 0.02
    return server


async def test_the_timeout_covers_the_whole_image(tmp_path):
    server = dripping()

    async with serving(tmp_path, server, timeout=0.3) as built:
        async with asyncio.timeout(5):
            with pytest.raises(ConnectionFailedError, match="0.3 seconds") as raised:
                await built.get_bytes(URL)
        await server.hung_up()

    assert raised.value.path == "/pokemon/me1-1/large"
    assert server.sent > 1
    assert not list(tmp_path.rglob("*.part"))


async def test_the_callers_own_timeout_is_the_callers(tmp_path):
    server = dripping()

    async with serving(tmp_path, server) as built:
        with pytest.raises(TimeoutError):
            async with asyncio.timeout(0.3):
                await built.get_bytes(URL)
        await server.hung_up()

        # Nothing is left waiting for the image that was given up.
        server.answers["/pokemon/me1-1/large"] = (IMAGE_HEAD, PNG)
        assert await built.get_bytes(URL) == PNG


async def test_a_cancelled_download_hangs_up_and_leaves_nothing(tmp_path):
    server = dripping()

    async with serving(tmp_path / "cache", server) as built:
        task = asyncio.create_task(built.download(URL, tmp_path / "out.png"))
        while not server.sent:
            await asyncio.sleep(0.01)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        await server.hung_up()

    assert not list(tmp_path.rglob("*"))


# ── Closing ──────────────────────────────────────────────────────────────────

async def test_closing_during_a_download_ends_it(tmp_path, monkeypatch):
    server    = dripping()
    listener  = await asyncio.start_server(server.serve, "127.0.0.1", 0)
    port      = listener.sockets[0].getsockname()[1]
    transport = AsyncHTTPXTransport(transport=LocalRoute(port))
    monkeypatch.setattr(
        "scrydex.images.ImageSession.default_transport", lambda self: transport,
    )
    built = ImageClient(ImagesConfig(directory=tmp_path))

    task = asyncio.create_task(built.get_bytes(URL))
    while not server.sent:
        await asyncio.sleep(0.01)
    await asyncio.gather(built.aclose(), built.aclose())

    with pytest.raises(LibraryError, match="closed"):
        await asyncio.wait_for(task, 5)
    await server.hung_up()
    assert not list(tmp_path.rglob("*"))
    listener.close()


# ── Credentials ──────────────────────────────────────────────────────────────

async def test_no_cookie_or_credential_reaches_the_host(tmp_path):
    head   = IMAGE_HEAD + b"Set-Cookie: a=b; Path=/\r\n"
    server = ImageServer({
        "/pokemon/me1-1/large": (head, PNG),
        "/pokemon/me1-2/large": (head, PNG),
    })
    options = {
        "headers": {"X-Api-Key": "secret", "Authorization": "secret"},
        "cookies": {"session": "secret"},
        "auth":    ("user", "secret"),
        "params":  {"token": "secret"},
    }

    async with serving(tmp_path, server, **options) as built:
        await built.get_bytes(URL)
        await built.get_bytes(URL.replace("me1-1", "me1-2"))

    assert len(server.heads) == 2
    for head in server.heads:
        lowered = head.lower()
        assert b"secret" not in lowered
        for name in (b"cookie", b"authorization", b"x-api-key"):
            assert name not in lowered


async def test_a_proxy_and_a_netrc_file_add_no_credential(tmp_path, monkeypatch):
    netrc = tmp_path / "netrc"
    netrc.write_text(f"machine {IMAGE_HOST} login user password secret")
    for name in ("_netrc", ".netrc"):
        (tmp_path / name).write_text(netrc.read_text())
    monkeypatch.setenv("NETRC", str(netrc))
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.setenv("HTTPS_PROXY", "http://user:secret@127.0.0.1:9")
    seen: list[httpx2.Request] = []

    async def answer(
        self: httpx2.AsyncHTTPTransport, request: httpx2.Request,
    ) -> httpx2.Response:
        seen.append(request)
        return httpx2.Response(
            200, headers={"content-type": "image/png"}, content=PNG,
        )

    monkeypatch.setattr(httpx2.AsyncHTTPTransport, "handle_async_request", answer)
    built = ImageClient(ImagesConfig(directory=tmp_path / "cache"))

    assert await built.get_bytes(URL) == PNG
    await built.aclose()

    assert len(seen) == 1
    assert "authorization" not in str(list(seen[0].headers)).lower()
