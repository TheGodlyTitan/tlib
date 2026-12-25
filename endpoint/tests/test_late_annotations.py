"""Covers annotations written without the ``__future__`` import.

This module leaves it out on purpose, as an SDK may. Python 3.14 then reads
each annotation late, in the class's own scope.
"""
from collections.abc import AsyncIterator, Iterator
from inspect import signature
from typing import TYPE_CHECKING, Any, get_type_hints
import pydoc
import sys

import pytest

from endpoint import (
    DefinitionError,
    ConfigurationError,
    AsyncResource,
    operation,
    Response,
    Resource,
    mount,
)

from library import AWAITED, Book, serve

if sys.version_info >= (3, 14):
    from annotationlib import Format, get_annotations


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
