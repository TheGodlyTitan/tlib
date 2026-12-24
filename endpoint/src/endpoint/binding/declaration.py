from __future__ import annotations
from typing import TYPE_CHECKING

from endpoint.errors import DefinitionError

if TYPE_CHECKING:
    from collections.abc import Container
    from typing import Any


__all__ = (
    "declared_members",
    "declared_params",
    "check_called",
    "Declaration",
    "check_name",
)


class Declaration:
    """Something declared on a component that may name path parameters."""

    def placeholders(self, seen: frozenset[type]) -> frozenset[str]:
        """Return every path parameter reachable through this one.

        Parameters
        ----------
        seen
            Component classes already being read, so one that mounts
            itself does not recurse.
        """
        raise NotImplementedError


def declared_members(kind: type[Any]) -> dict[str, Any]:
    """Return a class's attributes, its own replacing inherited ones."""
    return {
        attribute: value
        for klass in reversed(kind.__mro__)
        for attribute, value in vars(klass).items()
    }


def declared_params(
    kind: type[Any],
    seen: frozenset[type] = frozenset(),
) -> frozenset[str]:
    """Return every path parameter a class's declarations name.

    Parameters
    ----------
    seen
        Classes already being read, which add nothing more.
    """
    if kind in seen:
        return frozenset()
    names: set[str] = set()
    for value in declared_members(kind).values():
        if isinstance(value, Declaration):
            names |= value.placeholders(seen | {kind})
    return frozenset(names)


def check_called(decorator: str, argument: object) -> None:
    """Raise if a decorator was written without parentheses.

    Parameters
    ----------
    argument
        What the decorator was given where a string or `None` belongs. A
        function there is the declaration itself.

    Raises
    ------
    `DefinitionError`
        If `argument` is callable.
    """
    if callable(argument):
        raise DefinitionError(f"write @{decorator}() with parentheses")


def check_name(owner: type[Any], name: str, reserved: Container[str]) -> None:
    """Raise if a declaration takes a name its owner already uses.

    Raises
    ------
    `DefinitionError`
        If `name` is in `reserved`. An attribute would hide the
        declaration, or the declaration a method Endpoint calls.
    """
    if name in reserved:
        raise DefinitionError(
            f"{owner.__name__}.{name} takes a name Endpoint uses itself; "
            f"name the declaration something else",
        )
