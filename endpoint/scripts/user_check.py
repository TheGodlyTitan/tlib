"""Uses an installed Endpoint the way its user would.

`check_package.py` copies this outside the repository and runs it in a clean
environment. Its argument is the extra that was installed, or nothing.
"""
from __future__ import annotations
from collections.abc import Callable
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, HTTPServer
from importlib.metadata import version
from importlib.util import find_spec
from pathlib import Path
from threading import Thread
from typing import assert_type
import asyncio
import sys

import endpoint
import endpoint.testing
from endpoint import (
    AsyncClient,
    AsyncNamespace,
    Client,
    ConfigurationError,
    MsgspecAdapter,
    Namespace,
    namespace,
    operation,
    PydanticAdapter,
    ResponseAdapter,
)


ADAPTERS: dict[str, Callable[[], ResponseAdapter]] = {
    "pydantic": PydanticAdapter,
    "msgspec":  MsgspecAdapter,
}
EXTRA = sys.argv[1] if len(sys.argv) > 1 else ""


@dataclass
class Book:
    id: int


class Books(Namespace[Book]):
    @operation.get("/books/{book_id}")
    def get(self, book_id: int) -> Book: ...


class AsyncBooks(AsyncNamespace[Book]):
    @operation.get("/books/{book_id}")
    async def get(self, book_id: int) -> Book: ...


class Library(Client):
    @namespace()
    def books(self) -> Books: ...


class AsyncLibrary(AsyncClient):
    @namespace()
    def books(self) -> AsyncBooks: ...


class Handler(BaseHTTPRequestHandler):
    """Answers every read with one book."""

    def do_GET(self) -> None:
        body = b'{"id": %s}' % self.path.rpartition("/")[2].encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        """Stay silent."""


async def ask(host: str) -> Book:
    """Return one book through the awaited client."""
    async with AsyncLibrary(host=host) as library:
        return await library.books.get(2)


def main() -> None:
    """Check the installation, then call a server on this machine."""
    package = Path(endpoint.__file__).parent
    assert "site-packages" in package.parts, package
    assert (package / "py.typed").exists()
    assert version("endpoint")
    for module in (endpoint, endpoint.testing):
        for name in module.__all__:
            getattr(module, name)

    adapters: list[ResponseAdapter | None] = [None]
    for name, make in ADAPTERS.items():
        assert (find_spec(name) is not None) == (name == EXTRA), name
        if name == EXTRA:
            adapters.append(make())
            continue
        try:
            make()
        except ConfigurationError as exc:
            assert f"endpoint[{name}]" in str(exc)
        else:
            raise AssertionError(f"{make} works without {name}")

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        host = f"http://127.0.0.1:{server.server_port}"
        for adapter in adapters:
            with Library(host=host, adapter=adapter) as library:
                book = library.books.get(1)
                assert_type(book, Book)
                assert book == Book(1)
        assert asyncio.run(ask(host)) == Book(2)
        server.shutdown()


if __name__ == "__main__":
    main()
