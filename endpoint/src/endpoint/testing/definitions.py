"""Finds a broken declaration without calling it."""
from __future__ import annotations
from typing import TYPE_CHECKING, cast

from endpoint.binding import declared_members
from endpoint.mounts import Mount
from endpoint.operations import BaseOperation

if TYPE_CHECKING:
    from endpoint.clients import BaseClient
    from endpoint.components import BaseComponent


__all__ = (
    "check_operations",
)


def check_operations(client: BaseClient) -> None:
    """Raise for the first operation whose declaration is broken.

    Resolves every operation reachable from the client, each of its
    `formats` included, as its first call would. Sends nothing, and no
    operation counts as called.

    Raises
    ------
    `DefinitionError`
        If a mount or an operation cannot be resolved.

    Examples
    --------
    .. code-block:: python

        def test_every_declaration_is_sound():
            check_operations(Blog(transport=MockTransport([])))
    """
    check_members(client, ())


def check_members(
    parent:  BaseClient | BaseComponent,
    lineage: tuple[type[BaseComponent], ...],
) -> None:
    """Resolve each operation beneath one client or mounted component."""
    kind = type(parent)
    for value in declared_members(kind).values():
        if isinstance(value, Mount):
            if value.resolve_child() not in lineage:
                child = value.__get__(parent, kind)
                check_members(child, child.lineage)
        elif isinstance(value, BaseOperation):
            for each in (value, *map(value.in_format, value.formats)):
                # Refuses a client itself, in words that say what to do.
                each.plan_for(cast("BaseComponent", parent))
