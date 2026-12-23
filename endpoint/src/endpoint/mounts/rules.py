from __future__ import annotations
from typing import TYPE_CHECKING

from endpoint.errors import DefinitionError
from endpoint.clients import BaseClient
from endpoint.components import BaseComponent

if TYPE_CHECKING:
    from typing import Any


__all__ = (
    "check_mount",
)


def check_mount(kind: str, owner: type[Any], name: str) -> None:
    """Raise if a mount of `kind` is not legal on `owner`.

    Enforces the rule separating the two component kinds: a namespace is
    reachable directly from a client, a resource is not. Checked while
    the class is being defined, so the rule never becomes a question
    about which one to use, and again when a mount is read, since a mixin
    is neither kind and its subclass may be either.

    Raises
    ------
    `DefinitionError`
        If a namespace is mounted on a component, or a resource on a
        client.
    """
    on_client = issubclass(owner, BaseClient)

    if kind == "namespace" and issubclass(owner, BaseComponent):
        raise DefinitionError(
            f"{owner.__name__}.{name} is declared with @namespace but "
            f"{owner.__name__} is not a Client; a namespace mounts on a "
            f"client and a resource mounts on a namespace or resource",
        )
    if kind == "resource" and on_client:
        raise DefinitionError(
            f"{owner.__name__}.{name} is declared with @resource but "
            f"{owner.__name__} is a Client; use @namespace for a component "
            f"reachable directly from the client",
        )
