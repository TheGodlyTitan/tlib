"""Covers annotations written without the ``__future__`` import.

This module leaves it out on purpose, as an SDK may. Python 3.14 then reads
each annotation late, in the class's own scope.
"""
import sys

import pytest

from endpoint import DefinitionError, Namespace, operation

from library import Book, serve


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
    class Books(Namespace[Book]):
        @operation.get("/")
        def list(self) -> list[Book]: ...

        @operation.get("/search")
        def search(self, ids: list[int]) -> list[Book]: ...
    return Books


@pytest.mark.skipif(sys.version_info < (3, 14), reason="evaluated at once")
def test_a_name_that_is_not_there_is_still_refused():
    class Books(Namespace[Book]):
        @operation.get("/")
        def find(self, ids: Missing) -> Book: ...  # noqa: F821

    with pytest.raises(DefinitionError, match="annotates 'ids' as 'Missing'"):
        serve(Books).c.find(1)
