"""Asserts the types a caller sees, over a made-up client.

Not a test module: mypy and pyright read it and nothing runs it.
"""
from __future__ import annotations
from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass
from operator import attrgetter
from pathlib import Path
from typing import Annotated, Unpack, assert_type

import httpx2

from endpoint import (
    AsyncCache,
    AsyncClient,
    AsyncResource,
    AsyncStream,
    BearerAuth,
    Client,
    ClientOptions,
    Format,
    HTTPXTransport,
    MemoryCache,
    Resource,
    mount,
    AsyncHTTPXTransport,
    NotFoundError,
    operation,
    paginate,
    Query,
    Response,
    Result,
    RetryPolicy,
    Stream,
    XMLCodec,
)
from endpoint.testing import AsyncMockTransport, from_manifest, MockTransport


@dataclass
class Book:
    id: int


@dataclass
class Shelf:
    books: list[Book]

    @property
    def items(self) -> list[Book]:
        return self.books


@dataclass
class SparseShelf:
    books: list[Book] | None

    @property
    def items(self) -> list[Book] | None:
        return self.books


@dataclass
class Envelope[T]:
    data: T


FEED = Format("application/atom+xml", bytes)


class RemoteStore:
    """A caller's own awaited store."""

    async def get(self, key: str) -> bytes | None: ...
    async def set(self, key: str, value: bytes, ttl: int | None = None) -> None: ...
    async def delete(self, key: str) -> None: ...
    async def clear(self) -> None: ...


remote: AsyncCache = RemoteStore()


class Notes(Resource[Book]):
    PATH = "/{book_id}/notes"

    @operation.get("/{note_id}")
    def get(self, book_id: int, note_id: int) -> str: ...


class Books(Resource[Book]):
    @operation.get("/loose", next_page=lambda page, sent: None)
    def loose(self) -> list[Book]: ...

    @operation.get("/", next_page=lambda page, sent: None)
    def list(self, limit: Annotated[int, Query()] = 20) -> Shelf: ...

    @operation.get("/maybe", next_page=lambda page, sent: None)
    def maybe(self) -> Shelf | None: ...

    @operation.get("/boxed", next_page=lambda page, sent: None)
    def boxed(self) -> Result[Shelf]: ...

    @operation.get("/sparse", next_page=lambda page, sent: None)
    def sparse(self) -> SparseShelf: ...

    @operation.get("/{book_id}", formats=(FEED,))
    def get(self, book_id: int) -> Book: ...

    @operation("HEAD", "/{book_id}")
    def head(self, book_id: int) -> Response: ...

    @operation.post("/", status=201)
    def add(self, body: Book) -> Result[Book]: ...

    @operation.put("/{book_id}")
    def replace(self, book_id: int, body: Book) -> Book: ...

    @operation.patch("/{book_id}")
    def edit(self, book_id: int, body: dict[str, int]) -> Book: ...

    @operation.delete("/{book_id}")
    def remove(self, book_id: int) -> None: ...

    @operation.get("/{book_id}/text")
    def text(self, book_id: int) -> Stream: ...

    @operation.get(
        "/{book_id}/wrapped",
        response = Envelope[Book],
        unwrap   = attrgetter("data"),
    )
    def unwrapped(self, book_id: int) -> Book: ...

    @mount()
    def notes(self) -> Notes: ...


class AsyncNotes(AsyncResource[Book]):
    PATH = "/{book_id}/notes"

    @operation.get("/{note_id}")
    def get(self, book_id: int, note_id: int) -> str: ...


class AsyncBooks(AsyncResource[Book]):
    @operation.get("/loose", next_page=lambda page, sent: None)
    def loose(self) -> list[Book]: ...

    @operation.get("/", next_page=lambda page, sent: None)
    def list(self, limit: int = 20) -> Shelf: ...

    @operation.get("/maybe", next_page=lambda page, sent: None)
    def maybe(self) -> Shelf | None: ...

    @operation.get("/boxed", next_page=lambda page, sent: None)
    def boxed(self) -> Result[Shelf]: ...

    @operation.get("/{book_id}")
    def get(self, book_id: int) -> Book: ...

    @operation.get("/{book_id}/text")
    def text(self, book_id: int) -> AsyncStream: ...

    @operation.get("/{book_id}/title")
    async def title(self, book_id: int) -> str: ...

    @mount()
    def notes(self) -> AsyncNotes: ...


class Library(Client):
    HOST = "https://library.test"

    def __init__(self, token: str, **options: Unpack[ClientOptions]) -> None:
        super().__init__(auth=BearerAuth(token), **options)

    @mount()
    def books(self) -> Books: ...


class AsyncLibrary(AsyncClient):
    HOST = "https://library.test"

    @mount()
    def books(self) -> AsyncBooks: ...


def blocking(library: Library) -> None:
    # A union is accepted too, though what it gives is not typed.
    library.request("GET", "/n", int | None)
    library.follow("/n", Book | Shelf)
    library.books.request("GET", "/n", int | None)
    assert_type(library.books, Books)
    assert_type(library.books.get(1), Book)
    assert_type(library.books.get.using(FEED)(1), bytes)
    assert_type(library.books.list(limit=5), Shelf)
    assert_type(library.books.head(1), Response)
    assert_type(library.books.add(Book(1)), Result[Book])
    assert_type(library.books.add(Book(1)).value, Book)
    assert_type(library.books.replace(1, Book(1)), Book)
    assert_type(library.books.edit(1, {}), Book)
    assert_type(library.books.text(1), Stream)
    assert_type(library.books.unwrapped(1), Book)
    assert_type(library.books.notes.bind(book_id=1), Notes)
    assert_type(library.books.notes.get(1, 2), str)
    assert_type(library.books.list.pages(limit=5), Iterator[Shelf])
    assert_type(library.books.list.items(limit=5), Iterator[Book])
    assert_type(library.books.loose.items(), Iterator[Book])
    assert_type(library.books.boxed.items(), Iterator[Book])
    assert_type(library.books.maybe.items(), Iterator[Book])
    assert_type(library.books.sparse.items(), Iterator[Book])
    assert_type(library.request("GET", "/", Book), Book)
    assert_type(library.follow("https://library.test", Shelf), Shelf)
    with library as same, library.books.text(1) as stream:
        assert_type(same, Library)
        for chunk in stream:
            assert_type(chunk, bytes)
    walked = paginate(
        first = library.books.list(),
        token = lambda page: page.books[-1].id if page.books else None,
        fetch = lambda last: library.books.list(last),
    )
    assert_type(walked, Iterator[Shelf])


async def awaited(library: AsyncLibrary) -> None:
    assert_type(library.books, AsyncBooks)
    assert_type(await library.books.get(1), Book)
    assert_type(await library.books.title(1), str)
    assert_type(await library.books.notes.get(1, 2), str)
    assert_type(await library.books.text(1), AsyncStream)
    assert_type(library.books.list.pages(), AsyncIterator[Shelf])
    assert_type(library.books.list.items(), AsyncIterator[Book])
    assert_type(library.books.loose.items(), AsyncIterator[Book])
    assert_type(library.books.boxed.items(), AsyncIterator[Book])
    assert_type(library.books.maybe.items(), AsyncIterator[Book])
    assert_type(await library.request("GET", "/", Book), Book)
    assert_type(await library.follow("https://library.test", Shelf), Shelf)
    async with library as same:
        assert_type(same, AsyncLibrary)


Library(
    "token",
    transport = HTTPXTransport(),
    cache     = MemoryCache(),
    retry     = RetryPolicy(max_attempts=2),
    timeout   = 1.0,
)
Library("token", transport=MockTransport())


def manifests(path: Path, is_async: bool) -> None:
    assert_type(from_manifest(path), MockTransport)
    assert_type(from_manifest(path, is_async=True), AsyncMockTransport)
    assert_type(
        from_manifest(path, is_async=is_async),
        MockTransport | AsyncMockTransport,
    )


class Restored(Resource[Book]):
    ERRORS = {404: None}

    @operation.get("/", errors={404: None, 409: NotFoundError})
    def get(self) -> Book: ...


class RestoredLibrary(Library):
    ERRORS = {404: None}


class PlainLibrary(Library):
    CODECS = {"text/csv": None, "text/xml": XMLCodec()}


split_waits = (
    HTTPXTransport(timeout=httpx2.Timeout(3, connect=1)),
    HTTPXTransport(timeout=(1, 3, 3, None)),
    AsyncHTTPXTransport(timeout=httpx2.Timeout(3, connect=1)),
    AsyncHTTPXTransport(timeout=(1, 3, 3, None)),
)
