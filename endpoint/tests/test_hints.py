"""Covers reading a declaration's annotations where not all of them resolve.

This module leaves out the ``__future__`` import on purpose, and declares no
``Missing``: the annotations naming it must not resolve.
"""
from typing import Annotated, Any
import sys

import pytest

from endpoint import DefinitionError, PathTemplate
from endpoint.binding import plan_binding, type_hints


def plan_for(fn):
    return plan_binding(fn, PathTemplate.parse("/"))


def late(source):
    """Return the names of a module whose annotations are read late."""
    scope: dict[str, Any] = {"__name__": "late"}
    exec(compile(source, "late", "exec", dont_inherit=True), scope)
    return scope


@pytest.mark.parametrize("source", ["def go(): ...", "def go(*, self): ..."])
def test_a_declaration_without_a_receiver_is_refused(source):
    with pytest.raises(DefinitionError, match="take self"):
        plan_for(late(source)["go"])


def test_a_receiver_may_be_positional_only():
    def op(self, /, ids: int) -> None: ...

    assert plan_for(op).accepted == ("ids",)


def test_a_malformed_annotation_is_refused():
    def op(self, ids) -> None: ...

    op.__annotations__ = {"ids": "list["}
    with pytest.raises(DefinitionError, match="cannot be resolved"):
        plan_for(op)


def test_a_function_in_a_note_is_not_read_as_a_member():
    def op(self, ids) -> None: ...

    op.__annotations__ = {"ids": Annotated[str, lambda value: value]}
    assert list(type_hints(op)) == ["ids"]


class Holder[T]:
    def go(self, item: "T") -> "Missing": ...  # noqa: F821


def test_a_class_parameter_survives_another_failure():
    assert set(type_hints(Holder.go, Holder)) == {"item"}


@pytest.mark.skipif(sys.version_info < (3, 14), reason="evaluated at once")
def test_a_bare_hidden_type_is_read_in_the_module():
    books = late(
        "class Books:\n"
        "    def list(self): ...\n"
        "    def search(self, ids: list): ...\n",
    )["Books"]
    assert type_hints(books.search) == {"ids": list}


@pytest.mark.skipif(sys.version_info < (3, 14), reason="evaluated at once")
def test_a_class_scope_name_survives_another_failure():
    books = late(
        "class Books:\n"
        "    class Filter: pass\n"
        "    def go(self, f: Filter) -> Missing: ...\n",
    )["Books"]
    assert type_hints(books.go) == {"f": books.Filter}
