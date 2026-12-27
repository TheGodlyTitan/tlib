"""Covers annotations written without the ``__future__`` import.

This module leaves it out on purpose, as an SDK may. Python 3.14 then reads
each annotation late, in the class's own scope.
"""
from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass
from datetime import date  # noqa: F401 -- ruff finds the member instead
from functools import wraps
from inspect import signature
from typing import TYPE_CHECKING, Annotated, Any, get_type_hints
import pydoc
import sys

from pydantic import BaseModel
from pydantic.errors import PydanticSchemaGenerationError
import pytest

from endpoint import (
    PydanticAdapter,
    DefinitionError,
    ConfigurationError,
    AsyncResource,
    operation,
    Response,
    Resource,
    mount,
    Query,
)
from endpoint.testing import Route

from library import AWAITED, Book, serve

if sys.version_info >= (3, 14):
    from annotationlib import Format, get_annotations


@dataclass
class Item:
    """Shares its name with a class that some components below declare."""

    name: str = "module"


def shout(value):
    return f"module-{value}"


def test_an_operation_named_after_a_type_does_not_hide_it():
    if sys.version_info < (3, 14):
        with pytest.raises(TypeError):
            declare()
        return
    api = serve(declare(), b'[{"id": 1}]')
    assert api.c.list() == [Book(1)]
    assert api.c.search([1, 2]) == [Book(1)]
    assert api.transport.last.query == (("ids", "1"), ("ids", "2"))


def declare():
    class Books(Resource[Book]):
        @operation.get("/")
        def list(self) -> list[Book]: ...

        @operation.get("/search")
        def search(self, ids: list[int]) -> list[Book]: ...
    return Books


@pytest.mark.skipif(sys.version_info < (3, 14), reason="evaluated at once")
def test_a_name_that_is_not_there_is_still_refused():
    class Books(Resource[Book]):
        @operation.get("/")
        def find(self, ids: Missing) -> Book: ...  # noqa: F821

    with pytest.raises(DefinitionError, match="annotates 'ids' as 'Missing'"):
        serve(Books).c.find(1)


@pytest.mark.skipif(sys.version_info < (3, 14), reason="evaluated at once")
def test_a_name_an_enclosing_function_never_assigns():
    if TYPE_CHECKING:
        from nowhere import Absent

    class Books(Resource[Book]):
        @operation.get("/", response=Book)
        def find(self, key: int) -> Absent: ...

    class Shelves(Resource[Book]):
        @operation.get("/")
        def find(self, key: Absent) -> Book: ...

    assert serve(Books, b'{"id": 1}').c.find(2) == Book(1)
    with pytest.raises(DefinitionError, match="annotates 'key' as 'Absent'"):
        serve(Shelves).c.find(1)


@pytest.mark.skipif(sys.version_info < (3, 14), reason="evaluated at once")
def test_a_quoted_name_of_an_enclosing_function_is_read():
    Word = str

    class Books(Resource[Book]):
        # Python keeps `Word` only because `more` names it unquoted.
        @operation.get("/", response=Book)
        def find(self, word: "Word", more: Word = "y") -> "Nowhere": ...  # noqa: F821

    assert serve(Books, b'{"id": 1}').c.find("x") == Book(1)


@pytest.mark.skipif(sys.version_info < (3, 14), reason="evaluated at once")
def test_a_class_in_the_body_survives_a_hidden_type():
    class Books(Resource[Book]):
        class Filter(str):
            pass

        @operation.get("/")
        def list(self) -> list[Book]: ...

        @operation.get("/search")
        def search(self, ids: list[int], f: Filter) -> list[Book]: ...

    api = serve(Books, b"[]")
    assert api.c.search([1], Books.Filter("x")) == []
    assert api.transport.last.query == (("ids", "1"), ("f", "x"))


@pytest.mark.skipif(sys.version_info < (3, 14), reason="evaluated at once")
def test_the_body_is_read_first_where_an_operation_hides_a_type(mode):
    class Books(AsyncResource if mode is AWAITED else Resource):
        @dataclass
        class Item:
            id: int = 0

        type One = Item

        @operation.get("/")
        def list(self) -> dict: ...

        @operation.get("/")
        def date(self) -> dict: ...

        @operation.get("/1")
        def one(self, ids: list[int] | None = None) -> Item: ...

        @operation.get("/1")
        def aliased(self, ids: list[int] | None = None) -> One: ...

        @operation.get("/1")
        def bare(self, ids: list | None = None) -> Item: ...

        @operation.get("/1")
        def dated(self, day: date | None = None) -> Item: ...

    def books(self) -> Books: ...

    transport = mode.mock(routes=[Route.json("GET", "/1", {"id": 7})])
    api       = mode.library(transport, books=mount()(books))
    for name in ("one", "aliased", "bare", "dated"):
        found = mode.run(getattr(api.books, name))
        assert found == Books.Item(7), name


@pytest.mark.skipif(sys.version_info < (3, 14), reason="evaluated at once")
def test_a_method_named_as_an_imported_type_does_not_hide_the_body():
    class Books(Resource[Book]):
        @dataclass
        class Item:
            id: int = 0

        def date(self): ...

        @operation.get("/1")
        def one(self, day: date | None = None) -> Item: ...

    assert serve(Books, b'{"id": 7}').c.one() == Books.Item(7)


@pytest.mark.skipif(sys.version_info < (3, 14), reason="evaluated at once")
def test_a_marker_keeps_a_function_of_the_body():
    class Books(Resource[Book]):
        def shout(value):
            return f"class-{value}"

        def str(value):
            return f"text-{value}"

        @operation.get("/", response=Book)
        def plain(
            self,
            q: Annotated[int, Query(encoder=shout)],
            r: Annotated[int, Query(encoder=str)],
        ) -> Missing: ...  # noqa: F821

        @operation.get("/", response=Book)
        def hidden(
            self,
            q:   Annotated[int, Query(encoder=shout)],
            ids: list[int],
        ) -> Missing: ...  # noqa: F821

        @operation.get("/")
        def list(self) -> dict: ...

    api = serve(Books, b'{"id": 1}')
    api.c.plain(1, 2)
    assert api.transport.last.query == (("q", "class-1"), ("r", "text-2"))
    api.c.hidden(1, [2])
    assert api.transport.last.query == (("q", "class-1"), ("ids", "2"))


@pytest.mark.skipif(sys.version_info < (3, 14), reason="evaluated at once")
def test_a_decorator_may_change_an_annotation_beside_a_hidden_type():
    def marked(fn):
        @wraps(fn)
        def inner(*args): ...

        inner.__annotations__["q"] = Annotated[str, Query("changed")]
        inner.__annotations__["r"] = Annotated[str, Query("added")]
        return inner

    class Books(Resource[Book]):
        @operation.get("/")
        def list(self) -> dict: ...

        @operation.get("/search")
        @marked
        def search(self, ids: list, q: str, r) -> Book: ...

    api = serve(Books, b'{"id": 1}')
    assert api.c.search([1], "x", "y") == Book(1)
    assert api.transport.last.query == (
        ("ids", "1"), ("changed", "x"), ("added", "y"),
    )


@pytest.mark.skipif(sys.version_info < (3, 14), reason="evaluated at once")
def test_a_walk_is_described_where_a_type_is_not_there(mode):
    is_async = mode is AWAITED
    base     = AsyncResource if is_async else Resource
    kind     = AsyncIterator if is_async else Iterator

    if TYPE_CHECKING:
        from nowhere import Absent

    class Books(base):
        @operation.get("/")
        def find(self, key: Absent, size: int = 1) -> list[Book]: ...

    def books(self) -> Books: ...

    find = mode.library(mode.mock(), books=mount()(books)).books.find
    for walk, page in ((find.pages, list[Book]), (find.items, Any)):
        for form in (Format.FORWARDREF, Format.STRING):
            shown = signature(walk, annotation_format=form)
            assert list(shown.parameters) == ["key", "size"]
            assert shown.return_annotation == kind[page]
        read = get_annotations(walk, format=Format.FORWARDREF)
        assert read["key"].__forward_arg__ == "Absent"
        assert (read["size"], read["return"]) == (int, kind[page])
        assert "(key: Absent, size: int = 1) -> " in pydoc.render_doc(
            walk, renderer=pydoc.plaintext,
        )
        with pytest.raises(NameError, match="Absent"):
            get_type_hints(walk)
    written = get_annotations(find.pages, format=Format.STRING)
    assert written == {
        "key":    "Absent",
        "size":   "int",
        "return": f"collections.abc.{kind.__name__}[list[Book]]",
    }


@pytest.mark.skipif(sys.version_info < (3, 14), reason="evaluated at once")
def test_a_transport_class_is_read_without_its_annotations(mode):
    if TYPE_CHECKING:
        from nowhere import Absent

    class Static:
        @staticmethod
        def send(request: Absent) -> Absent:
            return Response(200)

        @staticmethod
        def close():
            pass

    class StaticAwaited:
        @staticmethod
        async def send(request: Absent) -> Absent:
            return Response(200)

        @staticmethod
        async def close():
            pass

    class Plain:
        def send(self, request: Absent) -> Absent:
            return Response(200)

        def close(self):
            pass

    kind = StaticAwaited if mode is AWAITED else Static
    api  = mode.client(host="https://a.test", transport=kind)
    assert mode.run(lambda: api.request("GET", "/", bytes)) == b""
    with pytest.raises(ConfigurationError, match="Plain is a class"):
        mode.client(host="https://a.test", transport=Plain)


class Rows[T](BaseModel):
    rows: list[T]


def declare_dates():
    class ByOperation(Resource):
        @operation.get("/today")
        def date(self) -> int: ...

        @operation.get("/")
        def all(self) -> Rows[date]: ...

    class ByMethod(Resource):
        def date(self): ...

        @operation.get("/")
        def all(self) -> Rows[date]: ...

        @operation.get("/nested")
        def nested(self) -> Rows[Rows[date]]: ...

    return ByOperation, ByMethod


@pytest.mark.skipif(sys.version_info < (3, 14), reason="evaluated at once")
def test_a_member_is_not_the_argument_of_a_pydantic_model():
    for kind in declare_dates():
        api = serve(kind, b'{"rows": ["2020-01-01"]}', adapter=PydanticAdapter())
        assert api.c.all() == Rows[date](rows=[date(2020, 1, 1)])
    api = serve(
        kind, b'{"rows": [{"rows": ["2020-01-01"]}]}', adapter=PydanticAdapter(),
    )
    assert api.c.nested().rows[0].rows == [date(2020, 1, 1)]


class Opaque:
    """A class Pydantic has no schema for."""


@pytest.mark.skipif(sys.version_info < (3, 14), reason="evaluated at once")
def test_a_model_pydantic_refuses_keeps_pydantics_own_error():
    class Items(Resource):
        @operation.get("/")
        def all(self) -> Rows[Opaque]: ...

    with pytest.raises(PydanticSchemaGenerationError, match="Opaque"):
        serve(Items).c.all()
