"""A made-up lending library, declared once per mode.

The engine's tests run through it, so none of them needs an example client.
`Mode` lets one test drive the blocking client and its awaited twin.
"""
from __future__ import annotations
from collections.abc import Callable
from dataclasses import dataclass
from inspect import isawaitable
from typing import Any
import asyncio

from endpoint import (
    AsyncNamespace,
    AsyncClient,
    AsyncStream,
    Namespace,
    namespace,
    operation,
    Client,
    Stream,
)
from endpoint.testing import AsyncMockTransport, MockTransport, Route


__all__ = (
    "AsyncLibrary",
    "AsyncBooks",
    "BLOCKING",
    "AWAITED",
    "Library",
    "Books",
    "HOST",
    "Book",
    "Mode",
)


HOST = "https://library.test"


@dataclass
class Book:
    id:    int
    title: str = ""


class Books(Namespace[Book]):
    PATH = "/books"

    @operation.get("/{book_id}")
    def get(self, book_id: object) -> Book: ...

    @operation.post("/")
    def add(self, body: Book) -> Book: ...

    @operation.delete("/{book_id}")
    def remove(self, book_id: object) -> None: ...

    @operation.get("/{book_id}/text")
    def text(self, book_id: object) -> Stream: ...


class AsyncBooks(AsyncNamespace[Book]):
    PATH = "/books"

    @operation.get("/{book_id}")
    async def get(self, book_id: object) -> Book: ...

    @operation.post("/")
    async def add(self, body: Book) -> Book: ...

    @operation.delete("/{book_id}")
    async def remove(self, book_id: object) -> None: ...

    @operation.get("/{book_id}/text")
    async def text(self, book_id: object) -> AsyncStream: ...


class Library(Client):
    HOST = HOST

    @namespace()
    def books(self) -> Books: ...


class AsyncLibrary(AsyncClient):
    HOST = HOST

    @namespace()
    def books(self) -> AsyncBooks: ...


@dataclass(frozen=True)
class Mode:
    """One execution mode: its client, its transport and how to run a call."""

    client:    type[Any]
    transport: type[Any]
    stream:    type[Any]

    def mock(self, *answers: Route | Exception, routes: Any = ()) -> Any:
        """Return a transport giving `answers` in turn, then `routes`."""
        transport = self.transport(routes)
        transport.script(*answers)
        return transport

    def library(self, transport: Any, options: Any = None, **attributes: Any) -> Any:
        """Return a client on `transport`, its class given `attributes`."""
        kind = type("Library", (self.client,), attributes)
        return kind(transport=transport, **(options or {}))

    def run(self, operate: Callable[[], Any]) -> Any:
        """Return what `operate` gives, awaited where this mode awaits."""
        async def go() -> Any:
            value = operate()
            return await value if isawaitable(value) else value
        return operate() if self is BLOCKING else asyncio.run(go())

    def read(self, open_stream: Callable[[], Any]) -> bytes:
        """Return the whole body of the stream `open_stream` gives."""
        async def go() -> bytes:
            stream = await open_stream()
            return b"".join([chunk async for chunk in stream])
        return b"".join(open_stream()) if self is BLOCKING else asyncio.run(go())


BLOCKING = Mode(Library, MockTransport, Stream)
AWAITED  = Mode(AsyncLibrary, AsyncMockTransport, AsyncStream)
