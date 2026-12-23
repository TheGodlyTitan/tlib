"""Holds calls and declarations a type checker must refuse.

Every `type: ignore` here is a test. Both checkers report one that hides
nothing, so accepting a line below fails the type check.
"""
# pyright: reportUnnecessaryTypeIgnoreComment=true
from __future__ import annotations

from endpoint import (
    BearerAuth,
    Client,
    namespace,
    Namespace,
    operation,
    PathTemplate,
    RetryPolicy,
)

from accepted import AsyncLibrary, Book, FEED, Library


def calls(library: Library) -> None:
    library.books.get()                            # type: ignore[call-arg]
    library.books.get("one")                       # type: ignore[arg-type]
    library.books.get(1, 2)                        # type: ignore[call-arg]
    library.books.get(book=1)                      # type: ignore[call-arg]
    library.books.add({"id": 1})                   # type: ignore[arg-type]
    library.books.list(limit="5")                  # type: ignore[arg-type]
    library.books.list.pages(limit="5")            # type: ignore[arg-type]
    library.books.get.using(FEED)("one")           # type: ignore[arg-type]
    library.books.borrow(1)                        # type: ignore[attr-defined]
    library.magazines                              # type: ignore[attr-defined]
    library.request("GET", 1, Book)                # type: ignore[call-overload]


def text(library: Library) -> str:
    return library.books.get(1)                    # type: ignore[return-value]


def number(library: Library) -> int:
    return library.request("GET", "/", Book)       # type: ignore[return-value]


def results(library: Library) -> None:
    library.books.get(1).title                     # type: ignore[attr-defined]


async def modes(library: Library, awaited: AsyncLibrary) -> None:
    await library.books.get(1)                     # type: ignore[misc]
    awaited.books.get(1).id                        # type: ignore[attr-defined]
    with awaited:                                  # type: ignore[attr-defined]
        pass
    for page in awaited.books.list.pages():        # type: ignore[attr-defined]
        pass


Library()                                          # type: ignore[call-arg]
Library("token", timeout="soon")                   # type: ignore[arg-type]
Library("token", colour="red")                     # type: ignore[call-arg]
Client(auth="token")                               # type: ignore[arg-type]
BearerAuth(token=None)                             # type: ignore[arg-type]
RetryPolicy(max_attempts="3")                      # type: ignore[arg-type]
PathTemplate.parse(1)                              # type: ignore[arg-type]


class Books(Namespace[Book]):
    @operation.get(1)                              # type: ignore[arg-type]
    def unnamed(self) -> Book: ...

    @operation.get("/", colour="red")              # type: ignore[call-arg]
    def painted(self) -> Book: ...

    @operation.get("/", retry="yes")               # type: ignore[arg-type]
    def eager(self) -> Book: ...

    @namespace(path=1)          # type: ignore[call-overload, untyped-decorator]
    def nested(self) -> Books: ...
